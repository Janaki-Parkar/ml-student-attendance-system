
import os
import tempfile
from datetime import date, datetime
from pathlib import Path

import cv2
import mysql.connector
import numpy as np
import tkinter as tk
from openpyxl import Workbook
from PIL import Image, ImageTk
from tkinter import messagebox


BASE_DIR = Path(__file__).resolve().parent
FACE_DIR = BASE_DIR / "face"
CASCADE_PATH = BASE_DIR / "haarcascade_frontalface_default.xml"
MODEL_PATH = BASE_DIR / "home.pkl"
BACKGROUND_PATH = BASE_DIR / "register.jpg"


def load_dotenv():
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_dotenv()
RECOGNITION_MAX_CONFIDENCE = float(os.getenv("RECOGNITION_MAX_CONFIDENCE", "80"))


def db_connect():
    required = ("DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError("Set these database settings in .env: " + ", ".join(missing))
    return mysql.connector.connect(host=os.environ["DB_HOST"], user=os.environ["DB_USER"],password=os.environ["DB_PASSWORD"], database=os.environ["DB_NAME"],)


def configured_login():
    username = os.getenv("APP_USERNAME")
    password = os.getenv("APP_PASSWORD")
    if not username or not password:
        raise RuntimeError("Set APP_USERNAME and APP_PASSWORD in the .env file before starting.")
    return username, password


def connect_or_show_error():
    try:
        return db_connect()
    except (mysql.connector.Error, RuntimeError) as err:
        messagebox.showerror("Database setup", str(err))
        return None


def show_background(frame):
    if BACKGROUND_PATH.exists():
        frame._background_source = Image.open(BACKGROUND_PATH)
        frame._background_label = tk.Label(frame, borderwidth=0)
        frame._background_label.place(x=0, y=0, relwidth=1, relheight=1)
        frame._background_label.lower()

        def resize_background(event):
            size = (max(event.width, 1), max(event.height, 1))
            if getattr(frame, "_background_size", None) == size:
                return
            frame._background_size = size
            resized = frame._background_source.resize(size, Image.Resampling.LANCZOS)
            frame._background = ImageTk.PhotoImage(resized)
            frame._background_label.configure(image=frame._background)

        frame.bind("<Configure>", resize_background)
    else:
        frame.configure(bg="#333333")


def show_panel_background(panel):
    if BACKGROUND_PATH.exists():
        image = Image.open(BACKGROUND_PATH).resize((500, 420), Image.Resampling.LANCZOS)
        panel._panel_background = ImageTk.PhotoImage(image)
        panel._panel_background_label = tk.Label(panel, image=panel._panel_background, borderwidth=0)
        panel._panel_background_label.place(x=0, y=0, width=500, height=420)
        panel._panel_background_label.lower()


def center_page_content(page):
    background = getattr(page, "_background_label", None)
    positioned = []
    for widget in page.winfo_children():
        if widget is background or widget.winfo_manager() != "place":
            continue
        info = widget.place_info()
        positioned.append((widget, int(float(info.get("x", 0))), int(float(info.get("y", 0)))))

    def recenter(event):
        offset_x = (event.width - 800) // 2
        offset_y = (event.height - 720) // 2
        for widget, base_x, base_y in positioned:
            if widget.winfo_exists():
                widget.place_configure(x=base_x + offset_x, y=base_y + offset_y)

    page.bind("<Configure>", recenter, add="+")


class FirstPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        show_background(self)
        tk.Label(self, text="Login", font=("Arial", 25, "bold"), bg="#06083D", fg="#DC1E6A").place(x=150, y=95)
        border = tk.LabelFrame(self, bg="#333333")
        border.place(x=150, y=150, width=500, height=420)
        show_panel_background(border)
        tk.Label(border, text="Username", font=("Arial", 15, "bold"), bg="#06083D", fg="#DC1E6A").place(x=50, y=100)
        username = tk.Entry(border, width=40, bg="#FBF8EC", fg="#111111", font=("Arial", 15, "bold"))
        username.place(x=180, y=100, width=270, height=30)
        tk.Label(border, text="Password", font=("Arial", 15, "bold"), bg="#06083D", fg="#DC1E6A").place(x=50, y=180)
        password = tk.Entry(border, width=40, show="*", bg="#FBF8EC", fg="#111111", font=("Arial", 15, "bold"))
        password.place(x=180, y=180, width=270, height=30)

        def verify():
            try:
                expected_user, expected_password = configured_login()
            except RuntimeError as err:
                messagebox.showerror("Login setup", str(err))
                return
            if username.get() == expected_user and password.get() == expected_password:
                controller.show_frame(SecondPage)
            else:
                messagebox.showerror("Login", "Incorrect username or password.")

        tk.Button(border, text="Submit", command=verify, font=("Arial", 15, "bold")).place(x=200, y=260, width=100, height=38)
        password.bind("<Return>", lambda _event: verify())
        center_page_content(self)


class SecondPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#333333")
        show_background(self)
        last_registered_id = None
        last_registered_roll = None

        def photo():
            nonlocal last_registered_id, last_registered_roll
            last_registered_id = None
            last_registered_roll = None
            roll, name, course, year = (field.get().strip() for field in (roll_entry, name_entry, course_entry, year_entry))
            if not all((roll, name, course, year)):
                messagebox.showerror("Details required", "Enter roll number, name, course, and year.")
                return
            if not CASCADE_PATH.exists():
                messagebox.showerror("Missing file", f"Face detector file not found:\n{CASCADE_PATH}")
                return
            FACE_DIR.mkdir(exist_ok=True)
            db = connect_or_show_error()
            if db is None:
                return
            cam = None
            cursor = db.cursor()
            captured = 0
            try:
                cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM s")
                student_id = cursor.fetchone()[0]
                cursor.execute("SELECT 1 FROM s WHERE roll_no=%s", (roll,))
                if cursor.fetchone():
                    messagebox.showerror("Duplicate student", "That roll number already exists.")
                    return
                cursor.execute("INSERT INTO s (id, roll_no, Name, Course, year) VALUES (%s,%s,%s,%s,%s)",
                               (student_id, roll, name, course, year))
                db.commit()
                cam = cv2.VideoCapture(0)
                detector = cv2.CascadeClassifier(str(CASCADE_PATH))
                if not cam.isOpened():
                    raise RuntimeError("Could not open the camera.")
                messagebox.showinfo("Capture photos", "Look at the camera. Press Esc to stop after capturing images.")
                while captured < 10:
                    ok, frame = cam.read()
                    if not ok:
                        raise RuntimeError("Could not read from the camera.")
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    faces = detector.detectMultiScale(gray, 1.3, 5)
                    for x, y, w, h in faces:
                        captured += 1
                        cv2.imwrite(str(FACE_DIR / f"user.{student_id}.{captured}.jpg"), gray[y:y+h, x:x+w])
                        cv2.rectangle(frame, (x, y), (x+w, y+h), (255, 0, 0), 2)
                    cv2.imshow("Registration", frame)
                    if cv2.waitKey(1) == 27:
                        break
                if captured:
                    last_registered_id = student_id
                    last_registered_roll = roll
                    messagebox.showinfo("Registration", f"Student registered; captured {captured} face images. Train the model before detection.")
                else:
                    cursor.execute("DELETE FROM s WHERE id=%s", (student_id,))
                    db.commit()
                    messagebox.showerror("Registration cancelled", "No face images were captured; the student record was removed.")
            except (mysql.connector.Error, RuntimeError, cv2.error) as err:
                db.rollback()
                if "student_id" in locals():
                    try:
                        cursor.execute("DELETE FROM s WHERE id=%s", (student_id,))
                        db.commit()
                    except mysql.connector.Error:
                        db.rollback()
                    for image_path in FACE_DIR.glob(f"user.{student_id}.*.jpg"):
                        image_path.unlink(missing_ok=True)
                messagebox.showerror("Registration error", str(err))
            finally:
                if cam is not None:
                    cam.release()
                cv2.destroyAllWindows()
                cursor.close()
                db.close()

        def train():
            try:
                roll, name, course, year = (field.get().strip() for field in (roll_entry, name_entry, course_entry, year_entry))
                if not all((roll, name, course, year)):
                    raise RuntimeError("Fill in Roll No., Name, Course, and Year before training.")
                if last_registered_id is None or roll != last_registered_roll:
                    raise RuntimeError("Click Photo and capture this student's face images before training.")
                if not CASCADE_PATH.exists():
                    raise RuntimeError(f"Face detector file not found: {CASCADE_PATH}")
                student_images = list(FACE_DIR.glob(f"user.{last_registered_id}.*.jpg"))
                if not student_images:
                    raise RuntimeError("No photos were captured for this registration. Click Photo first.")
                detector = cv2.CascadeClassifier(str(CASCADE_PATH))
                recognizer = cv2.face.LBPHFaceRecognizer_create()
                samples, ids = [], []
                for image_path in FACE_DIR.glob("user.*.*.jpg"):
                    image = np.array(Image.open(image_path).convert("L"), dtype="uint8")
                    student_id = int(image_path.name.split(".")[1])
                    faces = detector.detectMultiScale(image)
                    for x, y, w, h in faces:
                        samples.append(image[y:y+h, x:x+w])
                        ids.append(student_id)
                if not samples:
                    raise RuntimeError("No usable faces found. Capture student photos again.")
                recognizer.train(samples, np.asarray(ids, dtype=np.int32))
                recognizer.write(str(MODEL_PATH))
                messagebox.showinfo("Training", f"Model trained with {len(samples)} face samples.")
            except (OSError, ValueError, RuntimeError, cv2.error) as err:
                messagebox.showerror("Training error", str(err))

        def detect():
            if not MODEL_PATH.exists():
                messagebox.showerror("Model missing", "Choose Train before starting face detection.")
                return
            if not CASCADE_PATH.exists():
                messagebox.showerror("Missing file", f"Face detector file not found:\n{CASCADE_PATH}")
                return
            db = connect_or_show_error()
            if db is None:
                return
            cam = None
            cursor = db.cursor()
            recognized_today = set()
            today = date.today()
            try:
                cursor.execute("SELECT roll_no, status FROM st_attendence WHERE DATE(`date`)=%s", (today,))
                today_status = {row[0]: row[1] for row in cursor.fetchall()}
                recognized_today.update(roll for roll, status in today_status.items() if status == "present")
                cursor.execute("SELECT id, roll_no FROM s")
                id_to_roll = {student_id: roll for student_id, roll in cursor.fetchall()}
                cam = cv2.VideoCapture(0)
                if not cam.isOpened():
                    raise RuntimeError("Could not open the camera.")
                recognizer = cv2.face.LBPHFaceRecognizer_create()
                recognizer.read(str(MODEL_PATH))
                detector = cv2.CascadeClassifier(str(CASCADE_PATH))
                while True:
                    ok, frame = cam.read()
                    if not ok:
                        raise RuntimeError("Could not read from the camera.")
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    for x, y, w, h in detector.detectMultiScale(gray, 1.2, 5):
                        student_id, confidence = recognizer.predict(gray[y:y+h, x:x+w])
                        roll = id_to_roll.get(student_id)
                        cv2.putText(frame, f"ID {student_id}  score {confidence:.0f}", (x, y+h+25),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
                        if confidence <= RECOGNITION_MAX_CONFIDENCE and roll is not None:
                            if roll not in recognized_today:
                                cursor.execute("UPDATE st_attendence SET `date`=%s, status='present' WHERE roll_no=%s AND DATE(`date`)=%s",
                                               (datetime.now(), roll, today))
                                if cursor.rowcount == 0:
                                    cursor.execute("INSERT INTO st_attendence (roll_no, `date`, status) VALUES (%s,%s,%s)",
                                                   (roll, datetime.now(), "present"))
                                db.commit()
                                recognized_today.add(roll)
                                today_status[roll] = "present"
                            cv2.putText(frame, str(roll), (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                        cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                    cv2.imshow("Face Recognition - Esc to finish", frame)
                    if cv2.waitKey(1) == 27:
                        break

                cursor.execute("SELECT roll_no FROM st_attendence WHERE DATE(`date`)=%s", (today,))
                already_recorded = {row[0] for row in cursor.fetchall()}
                cursor.execute("SELECT roll_no FROM s")
                all_rolls = {row[0] for row in cursor.fetchall()}
                for roll in all_rolls - already_recorded:
                    cursor.execute("INSERT INTO st_attendence (roll_no, `date`, status) VALUES (%s,%s,%s)",(roll, today, "absent"))
                db.commit()
                cursor.execute("SELECT status, COUNT(*) FROM st_attendence WHERE DATE(`date`)=%s GROUP BY status", (today,))
                totals = {status: count for status, count in cursor.fetchall()}
                messagebox.showinfo("Attendance",f"Attendance saved for {today}: {totals.get('present', 0)} present, "f"{totals.get('absent', 0)} absent.")
            except (mysql.connector.Error, RuntimeError, cv2.error, OSError) as err:
                db.rollback()
                messagebox.showerror("Attendance error", str(err))
            finally:
                if cam is not None:
                    cam.release()
                cv2.destroyAllWindows()
                cursor.close()
                db.close()

        tk.Label(self, text="Register", font=("Arial", 25, "bold"), bg="#06083D", fg="#DC1E6A").place(x=150, y=95)
        border = tk.LabelFrame(self, bg="#333333")
        border.place(x=150, y=150, width=500, height=420)
        show_panel_background(border)
        entries = []
        for label, y in (("Roll No.", 20), ("Name", 80), ("Course", 140), ("Year", 200)):
            tk.Label(border, text=label, font=("Arial", 15, "bold"), bg="#06083D", fg="#DC1E6A").place(x=50, y=y)
            entry = tk.Entry(border, width=40, font=("Arial", 15, "bold"))
            entry.place(x=180, y=y, width=270, height=30)
            entries.append(entry)
        roll_entry, name_entry, course_entry, year_entry = entries
        button_font = ("Arial", 15, "bold")
        tk.Button(self, text="Photo", command=photo, font=button_font).place(x=220, y=445)
        tk.Button(self, text="Train", command=train, font=button_font).place(x=375, y=445)
        tk.Button(self, text="Detect", command=detect, font=button_font).place(x=510, y=445)
        tk.Button(self, text="Back", command=lambda: controller.show_frame(FirstPage), font=button_font).place(x=515, y=511)
        tk.Button(self, text="Update", command=lambda: controller.show_frame(ThirdPage), font=button_font).place(x=220, y=511)
        tk.Button(self, text="View", command=lambda: controller.show_frame(FourthPage), font=button_font).place(x=375, y=511)
        center_page_content(self)


class ThirdPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        show_background(self)
        tk.Label(self, text="Update", font=("Arial", 25, "bold"), bg="#06083D", fg="#DC1E6A").place(x=150, y=95)
        border = tk.LabelFrame(self, bg="#333333")
        border.place(x=150, y=150, width=500, height=420)
        show_panel_background(border)
        fields = []
        for label, y in (("Roll no", 70), ("Course", 135), ("Year", 200)):
            tk.Label(border, text=label, bg="#06083D", fg="#DC1E6A", font=("Arial", 15, "bold")).place(x=50, y=y)
            entry = tk.Entry(border, width=40, bg="#FBF8EC", fg="#111111", font=("Arial", 15, "bold"))
            entry.place(x=180, y=y, width=270, height=30)
            fields.append(entry)

        def update():
            db = connect_or_show_error()
            if db is None:
                return
            cursor = db.cursor()
            try:
                cursor.execute("UPDATE s SET year=%s WHERE roll_no=%s AND Course=%s", (fields[2].get(), fields[0].get(), fields[1].get()))
                db.commit()
                messagebox.showinfo("Update", "Student updated." if cursor.rowcount else "No matching student was found.")
            except mysql.connector.Error as err:
                db.rollback()
                messagebox.showerror("Update error", str(err))
            finally:
                cursor.close()
                db.close()

        button_font = ("Arial", 15, "bold")
        tk.Button(self, text="Update", command=update, font=button_font).place(x=270, y=450)
        tk.Button(self, text="Back", command=lambda: controller.show_frame(SecondPage), font=button_font).place(x=450, y=450)
        center_page_content(self)


class FourthPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        show_background(self)
        tk.Label(self, text="View", font=("Arial", 25, "bold"), bg="#06083D", fg="#DC1E6A").place(x=150, y=95)
        border = tk.LabelFrame(self, bg="#333333")
        border.place(x=150, y=150, width=500, height=420)
        show_panel_background(border)
        fields = []
        for label, y in (("Course", 40), ("Year", 110), ("Start date (YYYY-MM-DD)", 180), ("End date (YYYY-MM-DD)", 250)):
            tk.Label(border, text=label, bg="#06083D", fg="#DC1E6A", font=("Arial", 12, "bold")).place(x=30, y=y)
            entry = tk.Entry(border, width=35, bg="#FBF8EC", fg="#111111", font=("Arial", 15, "bold"))
            entry.place(x=220, y=y, width=250, height=30)
            fields.append(entry)

        def view():
            db = connect_or_show_error()
            if db is None:
                return
            cursor = db.cursor()
            try:
                start = date.fromisoformat(fields[2].get().strip())
                end = date.fromisoformat(fields[3].get().strip())
                if start > end:
                    raise ValueError("Start date must be on or before end date.")
                query = ("SELECT s.roll_no,s.Name,s.Course,s.year,a.`date`,a.status "
                         "FROM st_attendence a JOIN s ON a.roll_no=s.roll_no "
                         "WHERE s.Course=%s AND s.year=%s AND DATE(a.`date`) BETWEEN %s AND %s ORDER BY a.`date`, s.roll_no")
                cursor.execute(query, (fields[0].get().strip(), fields[1].get().strip(), start, end))
                rows = cursor.fetchall()
                if not rows:
                    messagebox.showwarning("No attendance found","No attendance matches this course, year, and date range."
                        " Run Detect and press Esc to save today's attendance, then check the filters.")
                    return
                wb = Workbook()
                ws = wb.active
                ws.title = "Attendance"
                ws.append(["Roll no", "Name", "Course", "Year", "Date", "Status"])
                for row in rows:
                    ws.append(list(row))
                report_path = BASE_DIR / f"st_at_{datetime.now():%Y%m%d_%H%M%S_%f}.xlsx"
                try:
                    wb.save(report_path)
                except PermissionError:
                    report_dir = Path(tempfile.gettempdir()) / "student-attendance-reports"
                    report_dir.mkdir(parents=True, exist_ok=True)
                    report_path = report_dir / report_path.name
                    wb.save(report_path)
                try:
                    os.startfile(report_path)
                    messagebox.showinfo("Report", f"Exported {len(rows)} attendance records to {report_path.name}.")
                except OSError as err:
                    messagebox.showwarning(
                        "Report saved",
                        f"The report was saved, but Windows could not open it automatically.\n\n"f"File: {report_path}\n\n{err}")
            except (mysql.connector.Error, ValueError, OSError) as err:
                messagebox.showerror("Report error", str(err))
            finally:
                cursor.close()
                db.close()

        button_font = ("Arial", 15, "bold")
        tk.Button(self, text="View / Export", command=view, font=button_font).place(x=270, y=500)
        tk.Button(self, text="Back", command=lambda: controller.show_frame(SecondPage), font=button_font).place(x=470, y=500)
        center_page_content(self)


class Application(tk.Tk):
    def __init__(self):
        super().__init__()
        window = tk.Frame(self)
        window.pack(fill="both", expand=True)
        window.grid_rowconfigure(0, weight=1)
        window.grid_columnconfigure(0, weight=1)
        self.frames = {}
        for page in (FirstPage, SecondPage, ThirdPage, FourthPage):
            frame = page(window, self)
            self.frames[page] = frame
            frame.grid(row=0, column=0, sticky="nsew")
        self.show_frame(FirstPage)
        self.title("Student Attendance System")
        self.geometry("800x720")
        self.minsize(640, 576)

    def show_frame(self, page):
        self.frames[page].tkraise()


if __name__ == "__main__":
    Application().mainloop()
