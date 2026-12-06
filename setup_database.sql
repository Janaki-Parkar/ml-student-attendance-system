-- Run this script in MySQL Workbench or with the MySQL command-line client.
-- The course names below are examples; edit them accordingly

CREATE DATABASE IF NOT EXISTS j1;

USE j1;

CREATE TABLE IF NOT EXISTS courses (course_id INT AUTO_INCREMENT PRIMARY KEY,course_name VARCHAR(100) NOT NULL UNIQUE);

INSERT INTO courses (course_name) VALUES
  ('BCA'),
  ('BBA'),
  ('B.Com'),
  ('B.Sc'),
  ('BA'),
  ('MCA'),
  ('MBA'),
  ('M.Com'),
  ('M.Sc'),
  ('MA');

CREATE TABLE IF NOT EXISTS s (id INT PRIMARY KEY,roll_no VARCHAR(50) NOT NULL UNIQUE,Name VARCHAR(255) NOT NULL,Course VARCHAR(100) NOT NULL,year VARCHAR(20) NOT NULL);

CREATE TABLE IF NOT EXISTS st_attendence (roll_no VARCHAR(50) NOT NULL,`date` DATETIME NOT NULL,
  attendance_day DATE GENERATED ALWAYS AS (DATE(`date`)) STORED,status ENUM('present', 'absent') NOT NULL,
  UNIQUE KEY one_record_per_student_per_day (roll_no, attendance_day),CONSTRAINT fk_attendance_student
    FOREIGN KEY (roll_no) REFERENCES s (roll_no)ON UPDATE CASCADEON DELETE CASCADE);
