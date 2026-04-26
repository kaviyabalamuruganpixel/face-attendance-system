CREATE DATABASE IF NOT EXISTS face_attendance;
USE face_attendance;

CREATE TABLE IF NOT EXISTS students (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reg_no VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    father_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) UNIQUE NOT NULL,
    course VARCHAR(100) NOT NULL DEFAULT 'Artificial Intelligence',
    college VARCHAR(150) NOT NULL DEFAULT 'Syed Ammal Engineering College',
    face_encoding LONGTEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    attendance_date DATE NOT NULL,
    status ENUM('Present', 'Absent') NOT NULL DEFAULT 'Absent',
    method VARCHAR(40) NOT NULL DEFAULT 'Dummy',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY unique_attendance (student_id, attendance_date),
    CONSTRAINT fk_attendance_student FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

INSERT INTO students (reg_no, name, father_name, email, course, college)
VALUES
('912824243001', 'Abdul azhem riyas khan', 'Riyas khan', 'abdulazhem@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243002', 'Abiwackas ali r', 'Rabick raja', 'abiwackas7373@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243003', 'Abinash.K', 'karthik', 'abinashkarthik@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243004', 'Ahamed Thambi R', 'Raja Mohamed', 'rajathambi2006@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243005', 'Ajay Aarthar Britto J', 'Jesudoss R', 'brittoj2006@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243006', 'Ananthi A', 'Ayyavu K', 'ananthias2007@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243007', 'Barkavi.M.V', 'Vasudevan.M.K', 'mv270225@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243008', 'Divya Sri. C', 'Chandran. S', 'Dhivya19032007@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243009', 'Elavarasu S', 'Stalin R', 'elavarasustalin@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243010', 'Giri prasadh.V', 'vasu krishnan.D', 'giriprasadh29@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243011', 'Haniga sri .R', 'Ramachandran.S', 'hanigahani582@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243012', 'HarikaraSuthan N.S', 'sivaji.N.V', 'harisuthann.s.12345@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243013', 'Harish kanna', 'Sakthivel M', 'harishharish19.2706@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243014', 'Harshitha.A.S', 'Saravanan.A. K', 'harshithasaran18@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243015', 'Karizma K', 'Kathiravan M', 'kathiravankarizma@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243016', 'Kaviya. B', 'Balamurugan .I', 'balakavya37@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243017', 'kughan J N', 'Jothi murugan P', 'j.n.kughan7708@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243018', 'Mahalakshmi K', 'Kottai samy', 'ovnidolu7@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243019', 'Manoshiha R', 'Ravikumar', 'manoshiha10b@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243020', 'Marish V', 'Vadivel murugan E', 'velmarish2005@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243021', 'Mathu Sri.S', 'Saravanan.S', 'karnasri21081986@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243022', 'Mohajith.S', 'selavaraj', 'selvajith914@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243023', 'Mohamed Asman.M', 'Mohamed Anas', 'mohamedasman473@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243024', 'Mohamed Nabil.I', 'Ibrahim kani', 'mohamednabil62416@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243025', 'Nagarajan.G.M.', 'ManikandanG.J.', 'gmnagarajan8@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243026', 'Narmtha Vinarans .T', 'Thomas Francis Kumar.A', 'narmathavinarasi335@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243027', 'Nifla.K', 'Kamarudeen.N', 'niflakamarudeen@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243028', 'Noorul Azmina A', 'Alla Pitchai M', 'azminanoorul@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243029', 'Noorul Haajira. F', 'Farook All.S', 'noorulhaajira29@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243030', 'Padmavathi .N.V', 'Venkata krishnan N .M', 'nnvenka1196@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243031', 'Parthasarathi K R', 'Rajendran K R', 'imsarathyv96@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243032', 'Parthipan S', 'Sekar P', 'parthipanaids2007@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243033', 'Pradeepa R', 'Ramesh K', 'pradeepa.20007@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243034', 'Prathysha B', 'Babukumar S', 'prathyshababu700@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243035', 'Pushparya J.J', 'Jegadeesan I. T', 'jjsurya84@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243036', 'Raasim S', 'Syed Hakkim', 'raasim@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243037', 'Raja Sivam J', 'Jeevarantham S', 'rajasivamj@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243038', 'Rithika R', 'Rajamanickam M', 'rithikaraju2006@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243039', 'Roopa sri.A', 'Ashokan.B', 'roopaashokan19@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243040', 'Sabiyaa A.F', 'Fakrudeeen Aly Ahamed A', 'sabiyaasablyaa@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243041', 'Safrin Nisha I', 'K.Ibrahim', 'safrin1803@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243042', 'Sakthi Santhosh.N', 'Navasakthi.B', 'santhoshsakthi800@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243043', 'Sakthivel M', 'Muniyasamy V', 'msd822034@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243044', 'Santhosh I', 'Ilangovan S', 'santhoshilangovan53@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243045', 'Santhosh pandi B', 'Baskaran V', 'bsanthoshpandi188@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243046', 'Santhoshmanikandan S R', 'Rameshbabu S R', 'mani.santhosh.s.r@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243047', 'Shalini M', 'Muniyasamy P', 'muniyasamyshalini@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243048', 'Shashyith V', 'Vetri Chelvan V', 'shashyith.v20@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243049', 'Sindhu Bharathi R G', 'Gnana Sekaran R', 'sindhubharathi145@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243050', 'Soundarya Lakshmi T c', 'chandrasekaran T.K', 'soundaryalakshmitc@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243051', 'Subhiksha S', 'Suresh kumar K', 'skxsha30@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243052', 'Suhaina Arifa N', 'Nagoor Mydeen P', 'suhainaarifa04@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243053', 'Swetha.P', 'pandiselvam .B', 'swethaswetha032007@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243054', 'Theva Dharshni P', 'Ponraj C', 'dharshniponraj07@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243055', 'Udhaya Harish M', 'Muthukumar', 'udhayaharishh20007@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243056', 'Udhaya Harish M', 'Muthukumar', 'udhayaharishhh20007@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243057', 'Ushanandhini.T. B', 'Balan.T.R', 'ushanandhini1207@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243058', 'Vaishnavi.V. J', 'Jegan Mohan V.S', 'jeganmohon@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243059', 'Veera sanjay. S', 'Shanmuga sundhram. V', 'veera07102006@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College'),
('912824243060', 'Vijayaragavan.M', 'Mayakrishnan.V', 'vijayprotners5@gmail.com', 'Artificial Intelligence', 'Syed Ammal Engineering College')
ON DUPLICATE KEY UPDATE
    name = VALUES(name),
    father_name = VALUES(father_name),
    email = VALUES(email),
    course = VALUES(course),
    college = VALUES(college);

DELIMITER //

CREATE PROCEDURE seed_dummy_attendance()
BEGIN
    DECLARE day_offset INT DEFAULT 1;
    WHILE day_offset <= 7 DO
        INSERT IGNORE INTO attendance (student_id, attendance_date, status, method)
        SELECT
            s.id,
            DATE_SUB(CURDATE(), INTERVAL day_offset DAY),
            CASE WHEN RAND() > 0.25 THEN 'Present' ELSE 'Absent' END,
            'Dummy'
        FROM students s;
        SET day_offset = day_offset + 1;
    END WHILE;
END //

DELIMITER ;

CALL seed_dummy_attendance();

DROP PROCEDURE seed_dummy_attendance;
