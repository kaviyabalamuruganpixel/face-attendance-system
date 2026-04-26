# Face Recognition Attendance System

## Features
- Login page with Student / Teacher option.
- Student login with `name` + roll number (`912824243001` to `912824243060`).
- Face registration and attendance marking by camera scan.
- Per-student attendance records with graph and low-attendance alert (< 75%).
- Teacher portal with all 60 students list, student-wise details, and low-attendance section.
- MySQL database with required fields:
  - Student Name
  - Father's Name
  - Email ID
  - Course: Artificial Intelligence
  - College: Syed Ammal Engineering College

## Setup
1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Create MySQL database and seed data:
   ```bash
   mysql -u root -p < db_init.sql
   ```

3. Set MySQL connection using environment variables (recommended):
   - `DB_HOST` (default: `127.0.0.1`)
   - `DB_PORT` (default: `3306`)
   - `DB_USER` (default: `root`)
   - `DB_PASSWORD` (default: empty)
   - `DB_NAME` (default: `face_attendance`)

   Example (PowerShell):
   ```powershell
   $env:DB_HOST="127.0.0.1"
   $env:DB_PORT="3306"
   $env:DB_USER="root"
   $env:DB_PASSWORD="your_mysql_password"
   $env:DB_NAME="face_attendance"
   ```

4. Start the app:
   ```bash
   python app.py
   ```

5. Open:
   - `http://127.0.0.1:5000`

## Notes
- Default seed students are `Student 01` to `Student 60`.
- Roll numbers are exactly:
  - `912824243001` ... `912824243060`
- Dummy attendance is automatically generated for 7 previous days.
