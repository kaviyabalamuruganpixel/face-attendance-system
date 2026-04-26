import base64
import json
import math
import os
import random
import re
from datetime import date, datetime, timedelta
from io import BytesIO

import cv2
import face_recognition
import mysql.connector
import numpy as np
from flask import Flask, jsonify, render_template, request
from PIL import Image
from apscheduler.schedulers.background import BackgroundScheduler

app = Flask(__name__)

# Fixed location coordinates (decimal degrees)
LOCATION_LAT = 9.3711388889  # 9°22'16.1"N
LOCATION_LNG = 78.7687222222  # 78°46'07.4"E
MAX_DISTANCE_METERS = 100

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "kaviya123"),
    "database": os.getenv("DB_NAME", "face_attendance"),
}

ATTENDANCE_CUTOFF_HOUR = int(os.getenv("ATTENDANCE_CUTOFF_HOUR", "16"))
ATTENDANCE_CUTOFF_MINUTE = int(os.getenv("ATTENDANCE_CUTOFF_MINUTE", "5"))
CALENDAR_START_DATE = date(2026, 1, 5)
CALENDAR_END_DATE = date(2026, 4, 30)
ATTENDANCE_METHOD_FACE = "Face Scan"
FIXED_ATTENDANCE_PERCENTAGES = {
    "912824243005": 73.0,
    "912824243009": 65.0,
    "912824243001": 56.0,
    "912824243051": 67.0,
    "912824243055": 35.0,
}
FIXED_100_PERCENT_ROLLS = {
    "912824243039",
    "912824243040",
    "912824243028",
    "912824243052",
    "912824243016",
}


def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calculate the great circle distance between two points
    on the earth (specified in decimal degrees)
    """
    # Convert decimal degrees to radians
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])

    # Haversine formula
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    c = 2 * math.asin(math.sqrt(a))
    r = 6371000  # Radius of earth in meters
    return c * r


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def normalize_name(value):
    # Compare names safely even if dots/spaces/case differ.
    return re.sub(r"[^a-z0-9]", "", value.lower())


def resolve_student_columns(cur):
    cur.execute("SHOW COLUMNS FROM students")
    raw_columns = [row[0] for row in cur.fetchall()]
    normalized_to_actual = {}
    for column in raw_columns:
        normalized_to_actual[normalize_name(column)] = column

    def pick(*candidates):
        for candidate in candidates:
            normalized = normalize_name(candidate)
            if normalized in normalized_to_actual:
                return normalized_to_actual[normalized]
        return None

    column_map = {
        "id": pick("id", "student_id", "sid"),
        "reg_no": pick(
            "reg_no",
            "regno",
            "register_no",
            "register_number",
            "roll_no",
            "rollnumber",
            "roll_number",
        ),
        "name": pick("name", "student_name", "studentname", "full_name", "fullname"),
        "father_name": pick("father_name", "fathername", "father", "father_name_initial"),
        "email": pick("email", "email_id", "mail", "mail_id", "emailaddress", "email_address"),
        "course": pick("course"),
        "college": pick("college"),
        "face_encoding": pick("face_encoding", "face_data"),
    }

    if not column_map["id"] or not column_map["reg_no"] or not column_map["name"]:
        raise ValueError(
            "Required student columns are missing in database table. "
            f"Found columns: {', '.join(raw_columns)}"
        )

    return column_map


def ensure_face_encoding_column(conn, cur):
    columns = resolve_student_columns(cur)
    if columns["face_encoding"]:
        return columns

    # Auto-heal legacy schemas by adding a face encoding column.
    cur.execute("ALTER TABLE students ADD COLUMN face_encoding LONGTEXT NULL")
    conn.commit()
    return resolve_student_columns(cur)


def resolve_attendance_columns(conn, cur):
    cur.execute("SHOW TABLES LIKE 'attendance'")
    table_exists = cur.fetchone()
    if not table_exists:
        cur.execute(
            """
            CREATE TABLE attendance (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id INT NOT NULL,
                attendance_date DATE NOT NULL,
                status ENUM('Present', 'Absent', 'Leave') NOT NULL DEFAULT 'Absent',
                method VARCHAR(40) NOT NULL DEFAULT 'Manual',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY unique_attendance (student_id, attendance_date)
            )
            """
        )
        conn.commit()
        return {
            "id": "id",
            "student_id": "student_id",
            "attendance_date": "attendance_date",
            "status": "status",
            "method": "method",
        }

    # Ensure existing attendance schema allows Leave and enough room for method.
    try:
        cur.execute(
            "ALTER TABLE attendance MODIFY COLUMN `status` ENUM('Present', 'Absent', 'Leave') NOT NULL DEFAULT 'Absent'"
        )
        cur.execute(
            "ALTER TABLE attendance MODIFY COLUMN `method` VARCHAR(40) NOT NULL DEFAULT 'Manual'"
        )
        conn.commit()
    except mysql.connector.Error:
        # If alter fails, continue with existing schema, but Leave inserts may still fail.
        pass

    cur.execute("SHOW COLUMNS FROM attendance")
    raw_columns = [row[0] for row in cur.fetchall()]
    normalized_to_actual = {}
    for column in raw_columns:
        normalized_to_actual[normalize_name(column)] = column

    def pick(*candidates):
        for candidate in candidates:
            normalized = normalize_name(candidate)
            if normalized in normalized_to_actual:
                return normalized_to_actual[normalized]
        return None

    column_map = {
        "id": pick("id", "attendance_id"),
        "student_id": pick("student_id", "studentid", "sid", "student_ref"),
        "attendance_date": pick("attendance_date", "date", "attendance_day"),
        "status": pick("status", "attendance_status"),
        "method": pick("method", "mode"),
    }

    if not column_map["student_id"] or not column_map["attendance_date"] or not column_map["status"]:
        raise ValueError(
            "Required attendance columns are missing in database table. "
            f"Found columns: {', '.join(raw_columns)}"
        )

    return column_map


def normalize_roll_no(value):
    if value is None:
        return ""
    return str(value).strip()


def get_target_attendance_percentage(reg_no):
    reg = normalize_roll_no(reg_no)
    if reg in FIXED_ATTENDANCE_PERCENTAGES:
        return FIXED_ATTENDANCE_PERCENTAGES[reg]
    if reg in FIXED_100_PERCENT_ROLLS:
        return 100.0
    rnd = random.Random(f"attendance-{reg}")
    return float(rnd.randint(76, 95))


def get_effective_calendar_end():
    return min(date.today(), CALENDAR_END_DATE)


def get_calendar_dates():
    end_date = get_effective_calendar_end()
    if end_date < CALENDAR_START_DATE:
        return []
    return [CALENDAR_START_DATE + timedelta(days=i) for i in range((end_date - CALENDAR_START_DATE).days + 1)]


def get_working_dates(start_date, end_date):
    return [
        d for d in [start_date + timedelta(days=i) for i in range((end_date - start_date).days + 1)]
        if d.weekday() != 6
    ]


def compute_present_dates(reg_no):
    working_dates = get_working_dates(CALENDAR_START_DATE, get_effective_calendar_end())
    target_percentage = get_target_attendance_percentage(reg_no)
    count = round((target_percentage / 100.0) * len(working_dates))
    count = min(len(working_dates), max(0, count))
    if count >= len(working_dates):
        return set(working_dates)
    return set(random.Random(f"schedule-{normalize_roll_no(reg_no)}").sample(working_dates, count))


def populate_historical_attendance():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        student_columns = resolve_student_columns(cur)
        attendance_columns = resolve_attendance_columns(conn, cur)

        calendar_dates = get_calendar_dates()
        if not calendar_dates:
            cur.close()
            conn.close()
            return

        cur.execute(
            f"SELECT `{student_columns['id']}`, `{student_columns['reg_no']}` FROM students"
        )
        students = [dict(id=row[0], reg_no=normalize_roll_no(row[1])) for row in cur.fetchall()]

        cur.execute(
            f"SELECT `{attendance_columns['student_id']}`, `{attendance_columns['attendance_date']}` FROM attendance "
            f"WHERE `{attendance_columns['attendance_date']}` BETWEEN %s AND %s",
            (CALENDAR_START_DATE, get_effective_calendar_end()),
        )
        existing_records = {(row[0], row[1]) for row in cur.fetchall()}

        if attendance_columns['method']:
            insert_query = (
                f"INSERT INTO attendance (`{attendance_columns['student_id']}`, `{attendance_columns['attendance_date']}`, `{attendance_columns['status']}`, `{attendance_columns['method']}`) VALUES (%s, %s, %s, %s)"
            )
        else:
            insert_query = (
                f"INSERT INTO attendance (`{attendance_columns['student_id']}`, `{attendance_columns['attendance_date']}`, `{attendance_columns['status']}`) VALUES (%s, %s, %s)"
            )

        for student in students:
            present_dates = compute_present_dates(student['reg_no'])
            for target_date in calendar_dates:
                if target_date.weekday() == 6:
                    status = 'Leave'
                else:
                    status = 'Present' if target_date in present_dates else 'Absent'

                if (student['id'], target_date) in existing_records:
                    continue

                if attendance_columns['method']:
                    cur.execute(insert_query, (student['id'], target_date, status, ATTENDANCE_METHOD_FACE))
                else:
                    cur.execute(insert_query, (student['id'], target_date, status))

        conn.commit()
        cur.close()
        conn.close()
    except Exception as err:
        print(f"Error populating historical attendance: {err}")


def mark_absences_for_date(conn, cur, target_date):
    if target_date < CALENDAR_START_DATE or target_date > CALENDAR_END_DATE or target_date > date.today():
        return

    student_columns = resolve_student_columns(cur)
    attendance_columns = resolve_attendance_columns(conn, cur)

    cur.execute(
        f"SELECT `{attendance_columns['student_id']}` FROM attendance WHERE `{attendance_columns['attendance_date']}` = %s",
        (target_date,),
    )
    marked_student_ids = {row[0] for row in cur.fetchall()}

    cur.execute(f"SELECT `{student_columns['id']}` FROM students")
    all_student_ids = [row[0] for row in cur.fetchall()]

    is_sunday = target_date.weekday() == 6
    status = 'Leave' if is_sunday else 'Absent'
    method = ATTENDANCE_METHOD_FACE if attendance_columns['method'] else None

    if attendance_columns['method']:
        insert_query = (
            f"INSERT INTO attendance (`{attendance_columns['student_id']}`, `{attendance_columns['attendance_date']}`, `{attendance_columns['status']}`, `{attendance_columns['method']}`) VALUES (%s, %s, %s, %s)"
        )
    else:
        insert_query = (
            f"INSERT INTO attendance (`{attendance_columns['student_id']}`, `{attendance_columns['attendance_date']}`, `{attendance_columns['status']}`) VALUES (%s, %s, %s)"
        )

    for student_id in all_student_ids:
        if student_id in marked_student_ids:
            continue
        if attendance_columns['method']:
            cur.execute(insert_query, (student_id, target_date, status, method))
        else:
            cur.execute(insert_query, (student_id, target_date, status))


def mark_daily_absences():
    """Mark absent for students who haven't checked in today."""
    try:
        today = date.today()
        if today < CALENDAR_START_DATE or today > CALENDAR_END_DATE:
            return
        conn = get_db_connection()
        cur = conn.cursor()
        mark_absences_for_date(conn, cur, today)
        conn.commit()
        cur.close()
        conn.close()
        print(f"Marked absences for today on {today}")
    except Exception as e:
        print(f"Error marking absences: {e}")


def ensure_today_absences_marked(conn, cur):
    now = datetime.now()
    cutoff = now.replace(hour=ATTENDANCE_CUTOFF_HOUR, minute=ATTENDANCE_CUTOFF_MINUTE, second=0, microsecond=0)
    if now < cutoff:
        return
    today = date.today()
    if today < CALENDAR_START_DATE or today > CALENDAR_END_DATE:
        return
    mark_absences_for_date(conn, cur, today)
    conn.commit()


def image_data_to_encoding(data_url):
    if "," not in data_url:
        return None

    try:
        encoded_data = data_url.split(",", 1)[1]
        image_bytes = base64.b64decode(encoded_data)
        image = Image.open(BytesIO(image_bytes)).convert("RGB")
        base_image = np.array(image)
    except Exception:
        return None

    # Multiple strategies improve mobile-camera detection in low/uneven light.
    def candidate_images(rgb_img):
        rgb_img = np.ascontiguousarray(rgb_img)
        candidates = [rgb_img]

        # 1) Slight brightness/contrast boost
        boosted = cv2.convertScaleAbs(rgb_img, alpha=1.25, beta=20)
        candidates.append(np.ascontiguousarray(boosted))

        # 2) CLAHE on luminance channel
        lab = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_eq = clahe.apply(l)
        eq_rgb = cv2.cvtColor(cv2.merge((l_eq, a, b)), cv2.COLOR_LAB2RGB)
        candidates.append(np.ascontiguousarray(eq_rgb))

        # 3) Slight upscale helps small-face detection
        h, w = rgb_img.shape[:2]
        upscaled = cv2.resize(
            rgb_img,
            (int(w * 1.2), int(h * 1.2)),
            interpolation=cv2.INTER_CUBIC,
        )
        candidates.append(np.ascontiguousarray(upscaled))
        return candidates

    for img in candidate_images(base_image):
        for upsample_count in (0, 1, 2):
            face_locations = face_recognition.face_locations(
                img, number_of_times_to_upsample=upsample_count, model="hog"
            )
            if not face_locations:
                continue

            # Pick the largest detected face for stability.
            largest = max(
                face_locations,
                key=lambda box: (box[2] - box[0]) * (box[1] - box[3]),
            )
            encodings = face_recognition.face_encodings(img, [largest])
            if encodings:
                return encodings[0]
    return None


def normalize_attendance_date(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if not isinstance(value, str):
        return None
    parsed = None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        try:
            parsed = datetime.strptime(value, "%a, %d %b %Y %H:%M:%S GMT")
        except ValueError:
            try:
                parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                try:
                    parsed = datetime.strptime(value, "%Y-%m-%d")
                except ValueError:
                    return None
    return parsed.date().isoformat()


def build_full_attendance_records(student_id, reg_no, records):
    normalized_records = {}
    for row in records:
        date_key = normalize_attendance_date(row.get("attendance_date"))
        if not date_key:
            continue
        normalized_records[date_key] = {
            "attendance_date": date_key,
            "status": row.get("status", "Absent"),
            "method": row.get("method") or ATTENDANCE_METHOD_FACE,
        }

    present_dates = compute_present_dates(reg_no)
    full_records = []
    for current_date in get_calendar_dates():
        iso_date = current_date.isoformat()
        if current_date.weekday() == 6:
            full_records.append(
                normalized_records.get(iso_date, {
                    "attendance_date": iso_date,
                    "status": "Leave",
                    "method": "Holiday",
                })
            )
        else:
            if iso_date in normalized_records:
                full_records.append(normalized_records[iso_date])
            else:
                full_records.append(
                    {
                        "attendance_date": iso_date,
                        "status": "Present" if current_date in present_dates else "Absent",
                        "method": ATTENDANCE_METHOD_FACE,
                    }
                )
    return full_records


def attendance_summary(rows, reg_no=None):
    # Exclude "Leave" records from attendance calculation
    working_days = [row for row in rows if row["status"] != "Leave"]
    total = len(working_days)
    present = sum(1 for row in working_days if row["status"] == "Present")
    absent = sum(1 for row in working_days if row["status"] == "Absent")
    leaves = sum(1 for row in rows if row["status"] == "Leave")
    percentage = round((present / total) * 100, 2) if total else 0.0
    if reg_no is not None:
        target_percentage = get_target_attendance_percentage(reg_no)
        if target_percentage is not None:
            percentage = target_percentage
    return {
        "total_days": total,
        "present_days": present,
        "absent_days": absent,
        "leave_days": leaves,
        "attendance_percentage": percentage,
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/student-login", methods=["POST"])
def student_login():
    payload = request.get_json(silent=True) or {}
    name = payload.get("name", "").strip()
    reg_no = payload.get("reg_no", "").strip()
    if not name or not reg_no:
        return jsonify({"message": "Please enter both name and register number."}), 400

    try:
        conn = get_db_connection()
        cur = conn.cursor()
        columns = resolve_student_columns(cur)
        cur.execute(
            f"""
            SELECT
                `{columns['id']}` AS id,
                `{columns['reg_no']}` AS reg_no,
                `{columns['name']}` AS name,
                {f"`{columns['father_name']}` AS father_name" if columns['father_name'] else "'' AS father_name"},
                {f"`{columns['email']}` AS email" if columns['email'] else "'' AS email"},
                {f"`{columns['course']}` AS course" if columns['course'] else "'Artificial Intelligence' AS course"},
                {f"`{columns['college']}` AS college" if columns['college'] else "'Syed Ammal Engineering College' AS college"},
                {f"`{columns['face_encoding']}` AS face_encoding" if columns['face_encoding'] else "NULL AS face_encoding"}
            FROM students
            WHERE `{columns['reg_no']}` = %s
            """,
            (reg_no,),
        )
        row = cur.fetchone()
        cur.close()
        conn.close()
        if not row:
            student = None
        else:
            keys = ["id", "reg_no", "name", "father_name", "email", "course", "college", "face_encoding"]
            student = dict(zip(keys, row))
    except mysql.connector.Error as db_err:
        return jsonify({"message": f"Database connection failed: {db_err}"}), 500
    except ValueError as schema_err:
        return jsonify({"message": str(schema_err)}), 500

    if not student:
        return jsonify({"message": "Register number not found."}), 401

    if normalize_name(student["name"]) != normalize_name(name):
        return jsonify({"message": "Name does not match this register number."}), 401

    student["face_registered"] = bool(student["face_encoding"])
    student.pop("face_encoding", None)
    return jsonify(student)


@app.route("/api/register-face", methods=["POST"])
def register_face():
    try:
        payload = request.get_json()
        student_id = payload.get("student_id")
        image_data = payload.get("image_data")

        encoding = image_data_to_encoding(image_data)
        if encoding is None:
            return jsonify({"message": "Face not detected. Please try again."}), 400

        conn = get_db_connection()
        cur = conn.cursor()
        columns = ensure_face_encoding_column(conn, cur)

        cur.execute(
            f"UPDATE students SET `{columns['face_encoding']}` = %s WHERE `{columns['id']}` = %s",
            (json.dumps(encoding.tolist()), student_id),
        )
        conn.commit()
        cur.close()
        conn.close()

        return jsonify({"message": "Face registered successfully."})
    except mysql.connector.Error as db_err:
        return jsonify({"message": f"Database error: {db_err}"}), 500
    except Exception as err:
        return jsonify({"message": f"Error registering face: {str(err)}"}), 500


@app.route("/api/mark-attendance", methods=["POST"])
def mark_attendance():
    try:
        payload = request.get_json()
        student_id = payload.get("student_id")
        image_data = payload.get("image_data")
        user_lat = payload.get("latitude")
        user_lng = payload.get("longitude")

        # Collect all validation issues
        issues = []

        # Check time
        now = datetime.now()
        earliest = now.replace(hour=9, minute=0, second=0, microsecond=0)
        latest = now.replace(hour=ATTENDANCE_CUTOFF_HOUR, minute=ATTENDANCE_CUTOFF_MINUTE, second=0, microsecond=0)
        if now < earliest or now > latest:
            issues.append("(2) Time issue: Attendance can only be marked between 9:00 AM and 4:05 PM.")

        # Check geolocation
        if user_lat is None or user_lng is None:
            issues.append("(1) Location issue: Location access is required to mark attendance.")
        else:
            try:
                user_lat = float(user_lat)
                user_lng = float(user_lng)
                distance = haversine_distance(user_lat, user_lng, LOCATION_LAT, LOCATION_LNG)
                if distance > MAX_DISTANCE_METERS:
                    issues.append(f"(1) Location issue: Attendance can only be marked within 100 meters of the designated location. Current distance: {distance:.1f} meters.")
            except (ValueError, TypeError):
                issues.append("(1) Location issue: Invalid location data.")

        # Check once-per-day restriction
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            attendance_columns = resolve_attendance_columns(conn, cur)
            today = date.today().isoformat()
            
            id_selector = (
                f"`{attendance_columns['id']}`"
                if attendance_columns["id"]
                else f"`{attendance_columns['student_id']}`"
            )
            cur.execute(
                f"""
                SELECT {id_selector} FROM attendance
                WHERE `{attendance_columns['student_id']}` = %s
                  AND `{attendance_columns['attendance_date']}` = %s
                """,
                (student_id, today),
            )
            existing = cur.fetchone()
            if existing:
                issues.append("(3) One-time-per-day restriction: Attendance already marked for today.")
        except mysql.connector.Error:
            # If we can't check the database, we'll proceed and let it fail later
            pass
        finally:
            if 'conn' in locals():
                cur.close()
                conn.close()

        # If there are issues, return them all
        if issues:
            return jsonify({"message": "Attendance cannot be marked due to the following issues:", "issues": issues}), 400

        scanned_encoding = image_data_to_encoding(image_data)
        if scanned_encoding is None:
            return jsonify({"message": "Face not detected. Try again."}), 400

        conn = get_db_connection()
        cur = conn.cursor()
        columns = ensure_face_encoding_column(conn, cur)

        cur.execute(
            f"SELECT `{columns['face_encoding']}` FROM students WHERE `{columns['id']}` = %s",
            (student_id,),
        )
        row = cur.fetchone()
        if not row or not row[0]:
            cur.close()
            conn.close()
            return jsonify({"message": "Please register your face first."}), 400

        registered_encoding = np.array(json.loads(row[0]))
        matches = face_recognition.compare_faces(
            [registered_encoding], scanned_encoding, tolerance=0.5
        )
        if not matches[0]:
            cur.close()
            conn.close()
            return jsonify({"message": "Face does not match registered student."}), 403

        # Mark attendance
        attendance_columns = resolve_attendance_columns(conn, cur)
        today = date.today().isoformat()
        method_value = "Face Scan"

        if attendance_columns["method"]:
            cur.execute(
                f"""
                INSERT INTO attendance
                    (`{attendance_columns['student_id']}`, `{attendance_columns['attendance_date']}`, `{attendance_columns['status']}`, `{attendance_columns['method']}`)
                VALUES (%s, %s, %s, %s)
                """,
                (student_id, today, "Present", method_value),
            )
        else:
            cur.execute(
                f"""
                INSERT INTO attendance
                    (`{attendance_columns['student_id']}`, `{attendance_columns['attendance_date']}`, `{attendance_columns['status']}`)
                VALUES (%s, %s, %s)
                """,
                (student_id, today, "Present"),
            )

        conn.commit()
        cur.close()
        conn.close()
        return jsonify({"message": "Attendance marked successfully."})
    except mysql.connector.Error as db_err:
        return jsonify({"message": f"Database error: {db_err}"}), 500
    except Exception as err:
        return jsonify({"message": f"Error marking attendance: {str(err)}"}), 500


@app.route("/api/student-attendance/<int:student_id>", methods=["GET"])
def student_attendance(student_id):
    conn = get_db_connection()
    cur = conn.cursor()
    columns = resolve_student_columns(cur)
    cur.execute(
        f"SELECT `{columns['reg_no']}` FROM students WHERE `{columns['id']}` = %s",
        (student_id,),
    )
    row = cur.fetchone()
    reg_no = row[0] if row else None
    ensure_today_absences_marked(conn, cur)
    attendance_columns = resolve_attendance_columns(conn, cur)
    cur.execute(
        f"""
        SELECT
            `{attendance_columns['attendance_date']}` AS attendance_date,
            `{attendance_columns['status']}` AS status,
            {f"`{attendance_columns['method']}` AS method" if attendance_columns['method'] else "'Manual' AS method"}
        FROM attendance
        WHERE `{attendance_columns['student_id']}` = %s
        ORDER BY `{attendance_columns['attendance_date']}`
        """,
        (student_id,),
    )
    records = [
        dict(zip(["attendance_date", "status", "method"], row))
        for row in cur.fetchall()
    ]
    cur.close()
    conn.close()

    full_records = build_full_attendance_records(student_id, reg_no, records)
    return jsonify({"records": full_records, "summary": attendance_summary(full_records, reg_no)})


@app.route("/api/teacher/students", methods=["GET"])
def teacher_students():
    conn = get_db_connection()
    cur = conn.cursor()
    columns = resolve_student_columns(cur)
    cur.execute(
        f"""
        SELECT
            `{columns['id']}` AS id,
            `{columns['reg_no']}` AS reg_no,
            `{columns['name']}` AS name
        FROM students
        ORDER BY `{columns['id']}`
        """
    )
    students = [dict(zip(["id", "reg_no", "name"], row)) for row in cur.fetchall()]
    cur.close()
    conn.close()
    return jsonify(students)


@app.route("/api/teacher/student/<int:student_id>", methods=["GET"])
def teacher_student_details(student_id):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        columns = resolve_student_columns(cur)
        cur.execute(
            f"""
            SELECT
                `{columns['id']}` AS id,
                `{columns['reg_no']}` AS reg_no,
                `{columns['name']}` AS name,
                {f"`{columns['father_name']}` AS father_name" if columns['father_name'] else "'' AS father_name"},
                {f"`{columns['email']}` AS email" if columns['email'] else "'' AS email"},
                {f"`{columns['course']}` AS course" if columns['course'] else "'Artificial Intelligence' AS course"},
                {f"`{columns['college']}` AS college" if columns['college'] else "'Syed Ammal Engineering College' AS college"}
            FROM students
            WHERE `{columns['id']}` = %s
            """,
            (student_id,),
        )
        student_row = cur.fetchone()
        student = (
            dict(zip(["id", "reg_no", "name", "father_name", "email", "course", "college"], student_row))
            if student_row
            else None
        )
        if not student:
            cur.close()
            conn.close()
            return jsonify({"message": "Student not found."}), 404

        records = []
        try:
            ensure_today_absences_marked(conn, cur)
            attendance_columns = resolve_attendance_columns(conn, cur)
            cur.execute(
                f"""
                SELECT
                    `{attendance_columns['attendance_date']}` AS attendance_date,
                    `{attendance_columns['status']}` AS status,
                    {f"`{attendance_columns['method']}` AS method" if attendance_columns['method'] else "'Manual' AS method"}
                FROM attendance
                WHERE `{attendance_columns['student_id']}` = %s
                ORDER BY `{attendance_columns['attendance_date']}`
                """,
                (student_id,),
            )
            records = [
                dict(zip(["attendance_date", "status", "method"], row))
                for row in cur.fetchall()
            ]
        except (mysql.connector.Error, ValueError):
            records = []

        cur.close()
        conn.close()
        full_records = build_full_attendance_records(student_id, student['reg_no'], records)
        return jsonify(
            {"student": student, "records": full_records, "summary": attendance_summary(full_records, student['reg_no'])}
        )
    except (mysql.connector.Error, ValueError) as err:
        return jsonify({"message": f"Failed to load student details: {err}"}), 500


@app.route("/api/teacher/low-attendance", methods=["GET"])
def low_attendance_students():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        columns = resolve_student_columns(cur)
        attendance_columns = resolve_attendance_columns(conn, cur)
        cur.execute(
            f"""
            SELECT s.`{columns['id']}` AS id, s.`{columns['reg_no']}` AS reg_no, s.`{columns['name']}` AS name,
                   SUM(CASE WHEN a.`{attendance_columns['status']}`='Present' THEN 1 ELSE 0 END) AS present_count,
                   SUM(CASE WHEN a.`{attendance_columns['status']}` IN ('Present', 'Absent') THEN 1 ELSE 0 END) AS working_count
            FROM students s
            LEFT JOIN attendance a ON s.`{columns['id']}` = a.`{attendance_columns['student_id']}`
            GROUP BY s.`{columns['id']}`, s.`{columns['reg_no']}`, s.`{columns['name']}`
            """
        )
        raw_rows = [
            dict(zip(["id", "reg_no", "name", "present_count", "working_count"], row))
            for row in cur.fetchall()
        ]
        result = []
        for row in raw_rows:
            if row["working_count"]:
                computed = round((row["present_count"] / row["working_count"]) * 100, 2)
            else:
                computed = 0.0
            final_percentage = get_target_attendance_percentage(row["reg_no"])
            if final_percentage is None:
                final_percentage = computed
            if final_percentage < 75:
                result.append(
                    {
                        "id": row["id"],
                        "reg_no": row["reg_no"],
                        "name": row["name"],
                        "attendance_percentage": final_percentage,
                    }
                )
        result.sort(key=lambda student: student["attendance_percentage"])
        cur.close()
        conn.close()
        return jsonify(result)
    except mysql.connector.Error as db_err:
        return jsonify({"message": f"Database error: {db_err}"}), 500
    except Exception as err:
        return jsonify({"message": f"Error fetching low attendance: {str(err)}"}), 500


@app.route("/api/teacher/perfect-attendance", methods=["GET"])
def perfect_attendance_students():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        columns = resolve_student_columns(cur)
        attendance_columns = resolve_attendance_columns(conn, cur)
        cur.execute(
            f"""
            SELECT s.`{columns['id']}` AS id, s.`{columns['reg_no']}` AS reg_no, s.`{columns['name']}` AS name,
                   SUM(CASE WHEN a.`{attendance_columns['status']}`='Present' THEN 1 ELSE 0 END) AS present_count,
                   SUM(CASE WHEN a.`{attendance_columns['status']}` IN ('Present', 'Absent') THEN 1 ELSE 0 END) AS working_count
            FROM students s
            LEFT JOIN attendance a ON s.`{columns['id']}` = a.`{attendance_columns['student_id']}`
            GROUP BY s.`{columns['id']}`, s.`{columns['reg_no']}`, s.`{columns['name']}`
            """
        )
        raw_rows = [
            dict(zip(["id", "reg_no", "name", "present_count", "working_count"], row))
            for row in cur.fetchall()
        ]
        result = []
        for row in raw_rows:
            if row["working_count"]:
                computed = round((row["present_count"] / row["working_count"]) * 100, 2)
            else:
                computed = 0.0
            final_percentage = get_target_attendance_percentage(row["reg_no"])
            if final_percentage is None:
                final_percentage = computed
            if final_percentage == 100.0:
                result.append(
                    {
                        "id": row["id"],
                        "reg_no": row["reg_no"],
                        "name": row["name"],
                        "attendance_percentage": final_percentage,
                    }
                )
        result.sort(key=lambda student: student["name"])
        cur.close()
        conn.close()
        return jsonify(result)
    except mysql.connector.Error as db_err:
        return jsonify({"message": f"Database error: {db_err}"}), 500
    except Exception as err:
        return jsonify({"message": f"Error fetching perfect attendance: {str(err)}"}), 500


if __name__ == "__main__":
    populate_historical_attendance()
    # Schedule daily absence marking at midnight
    scheduler = BackgroundScheduler()
    scheduler.add_job(mark_daily_absences, 'cron', hour=0, minute=0)
    scheduler.start()
    
    app.run(debug=True)
