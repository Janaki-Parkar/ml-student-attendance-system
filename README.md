# ML Student Attendance System

A desktop student attendance application built with Python. It uses OpenCV face recognition to record attendance, MySQL to store student and attendance data, and Excel to export reports.

## Features

- Register students and capture face images with a webcam
- Train an LBPH face-recognition model
- Record present and absent status by date
- Update student year information
- Filter attendance reports by course, year, and date range
- Export attendance reports to Excel

## Technology

- Python and Tkinter
- OpenCV contrib (LBPH face recognizer)
- MySQL
- Pillow, NumPy, and openpyxl

## Requirements

- Windows
- Python 3.10 or later
- MySQL Server
- A webcam
- The project files `register.jpg` and `haarcascade_frontalface_default.xml`

Python package versions are pinned in `requirements.txt`. The contrib build of OpenCV is required for `cv2.face`; avoid installing another OpenCV package alongside it.

## Setup

1. Clone or download this repository and open a terminal in the project folder.
2. Install the Python packages:

   ```bash
   pip install -r requirements.txt
   ```

3. Create the MySQL database and tables by running `setup_database.sql` in MySQL Workbench or the MySQL command-line client. The script includes example courses; edit them to match the courses at your institution.
4. Create a `.env` file in the project folder based on `.env.example`. Set the application login and MySQL connection values. Keep `.env` private and do not commit it.
5. Start the application:

   ```bash
   python main.py
   ```

## Using the application

1. Sign in with the values configured as `APP_USERNAME` and `APP_PASSWORD` in `.env`.
2. On **Register**, enter the student's roll number, name, course, and year, then select **Photo** to capture face images.
3. Select **Train** to build the face-recognition model. Register and capture photos for students before training.
4. Select **Detect** to start attendance recognition. Press **Esc** to stop detection and save the remaining students as absent.
5. Select **View** to enter a course, year, and date range, then export the matching records to an Excel report.
6. Select **Update** to change a student's year.

Course names are entered as text in the application. Use the same spelling when registering students and filtering reports. The example course list is stored in the `courses` table for reference.

## Configuration

The `.env` file contains these settings:

| Setting | Purpose |
| --- | --- |
| `APP_USERNAME` | Application login name |
| `APP_PASSWORD` | Application login password |
| `DB_HOST` | MySQL server address |
| `DB_USER` | MySQL account name |
| `DB_PASSWORD` | MySQL account password |
| `DB_NAME` | Database name, usually `j1` |
| `RECOGNITION_MAX_CONFIDENCE` | Face-match acceptance threshold; higher values may increase false matches |

## Generated data and privacy

The application stores captured face images in `face/`, the trained model in `home.pkl`, and exported attendance reports as `st_at_*.xlsx`. These files can contain sensitive biometric or student data. They are excluded from Git by `.gitignore`; do not publish them.
