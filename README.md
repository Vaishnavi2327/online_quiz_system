# 🧠 Online Quiz System (Flask + MySQL)

A **web-based Quiz and Leaderboard System** designed for educational institutions.  
It supports secure institute-only registration, time-bound quizzes, automated scoring, and real-time leaderboards — built using **Flask** and **MySQL**.

---

## 🚀 Features

- **🎓 Institute Email Registration**  
  Only users with emails ending in `@iiitk.ac.in` can register.

- **🧍 Role-Based Access**  
  Distinct portals for **Admin**, **Paper Setter**, and **Student**.

- **🕒 Quiz Management**  
  Create, edit, and schedule quizzes within start/end times.

- **❌ Conditional Question Addition**  
  Questions can only be added before the quiz end time.

- **⚡ Automated Scoring & Leaderboards**  
  Instant feedback, per-quiz and overall marks tracking.

- **📊 Exportable Reports**  
  Download quiz leaderboards as Excel files.

- **💬 Flash Messages**  
  User-friendly success/error notifications throughout the application.

---

## 🧩 Technology Stack

| Layer | Technologies Used |
|--------|------------------|
| **Backend** | Python 3.x, Flask, Flask-MySQLdb |
| **Frontend** | HTML5, Jinja2, CSS (Bootstrap) |
| **Database** | MySQL |
| **Additional Libraries** | Pandas (for Excel export), Flask sessions, Flash utilities |

---

## 🗄️ Database Schema (ER Diagram – Text)

[USERS] (user_id PK)
|-- username
|-- password
|-- full_name
|-- email (@iiitk.ac.in enforced)
|-- contact
|-- role (student/admin/setter)
|
|-----------------------------|
| |
V V
[USER_ANSWERS] [LEADERBOARD]
|-- username FK |-- username FK
|-- quiz_id FK |-- marks
|-- q_no FK

  |                             ^
  |                             |
  |     (Many to one)           |  (Cumulative & per-quiz)
  V                             |
[QUESTIONS]---------------------[QUIZ_LEADERBOARD]
|-- q_no PK |-- username FK
|-- quiz_id FK |-- quiz_id FK
|-- question |-- marks
|-- a, b, c, d
|-- correct_answer
|-- marks
^
| (Many questions per quiz)
|
[QUIZZES]
|-- quiz_id PK
|-- quiz_name
|-- start_time
|-- end_time

[TEST_PERIOD]
|-- id PK
|-- start_time
|-- end_time



## ⚙️ Setup Instructions

### 1️⃣ Clone the Repository
```bash
git clone <repo-url>
cd <project-folder>
2️⃣ Install Requirements
bash
Copy code
pip install -r requirements.txt
3️⃣ Configure the Database
Create a MySQL database named emcq_system.

Update the MySQL credentials in app.py:

python
Copy code
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'your_password'
app.config['MYSQL_DB'] = 'emcq_system'
4️⃣ Initialize Tables
You can either:

Run the provided SQL schema file (if included), or

Let the app initialize automatically on first run.

5️⃣ Run the Project
bash
Copy code
python app.py
Then open your browser and visit:
👉 http://127.0.0.1:5000

🧠 Key Code Snippets
✅ Backend Email Enforcement
python
Copy code
if not email.lower().endswith('@iiitk.ac.in'):
    flash("Only institute emails ending with @iiitk.ac.in are allowed.")
    return redirect(url_for('register'))
✅ HTML Form Validation
html
Copy code
<input type="email" name="email"
       pattern="[a-zA-Z0-9._%+-]+@iiitk\.ac\.in"
       required>

📁 Project Structure
/templates          → HTML templates (Jinja2)
/static             → CSS / JS / Bootstrap assets
app.py              → Main Flask backend
schema.sql          → (Optional) Database setup file
🔐 Security Notes
Change app.secret_key in app.py before deployment.

Default Paper Setter credentials (ps@admin.com / password) are for testing only.

Use hashed passwords (e.g., via werkzeug.security) in production.

🧭 Future Enhancements
Add email verification during signup.

Include pagination for question display.

Implement quiz analytics dashboard for admins.

🧾 Results
All registration, quiz, and leaderboard features have been tested successfully.

Domain enforcement and time-locked question addition work as intended.

Excel export functionality validated.


Academic references project report for details

Developed by: C.R.Vaishnavi
Institution: IIITDM Kurnool
