from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_mysqldb import MySQL
from datetime import datetime, timedelta
import pandas as pd
from flask import send_file
from io import BytesIO

app = Flask(__name__)
app.secret_key = "replace-with-a-strong-secret"

# MySQL config - update password as needed
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'crvaish'
app.config['MYSQL_DB'] = 'emcq_system'
mysql = MySQL(app)

def get_test_times():
    cur = mysql.connection.cursor()
    cur.execute("SELECT start_time, end_time FROM test_period ORDER BY id DESC LIMIT 1")
    period = cur.fetchone()
    cur.close()
    
    if period:
        s_time = period[0].strftime("%b %d, %Y %H:%M:%S")
        end_time = period[1].strftime("%b %d, %Y %H:%M:%S")
    else:
        # Fallback if no test period set
        s_time = datetime.now().strftime("%b %d, %Y %H:%M:%S")
        end_time = (datetime.now() + timedelta(minutes=30)).strftime("%b %d, %Y %H:%M:%S")
    
    return s_time, end_time

def count():
    cur = mysql.connection.cursor()
    cur.execute("SELECT COUNT(*) FROM questions;")
    data = cur.fetchone()
    cur.close()
    return data
def count_for_quiz(quiz_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT COUNT(*) FROM questions WHERE quiz_id=%s", (quiz_id,))
    data = cur.fetchone()
    cur.close()
    return data[0]
def get_test_times_for_quiz(quiz_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT start_time, end_time FROM quizzes WHERE quiz_id=%s", (quiz_id,))
    period = cur.fetchone()
    cur.close()

    if period:
        s_time = period[0].strftime("%b %d, %Y %H:%M:%S")
        end_time = period[1].strftime("%b %d, %Y %H:%M:%S")
    else:
        s_time = datetime.now().strftime("%b %d, %Y %H:%M:%S")
        end_time = (datetime.now() + timedelta(minutes=30)).strftime("%b %d, %Y %H:%M:%S")

    return s_time, end_time

# --------------- Routes ---------------

@app.route('/')
def home():
    return render_template("home.html")

@app.route('/register', methods=["GET","POST"])
def register():
    if request.method == 'GET':
        return render_template("register.html")
    # POST
    fname = request.form.get('first_name','').strip()
    lname = request.form.get('last_name','').strip()
    full_name = f"{fname} {lname}".strip()
    email = request.form.get('email').strip()
    password = request.form.get('password')
    username = request.form.get('username').strip()
    contact = request.form.get('contact', '').strip()
    role = request.form.get('role', 'student').strip()  # support papersetter/admin if present

    if not email.lower().endswith('@iiitk.ac.in'):
        flash("Only institute emails ending with @iiitk.ac.in are allowed.")
        return redirect(url_for('register'))
    
    cur = mysql.connection.cursor()
    cur.execute(
    "INSERT INTO users (username, password, full_name, email, contact, role) VALUES (%s, %s, %s, %s, %s, %s)",
    (username, password, full_name, email, contact, role)
    )
    cur.execute("INSERT INTO leaderboard (username, marks) VALUES (%s, 0)", (username,))
    mysql.connection.commit()
    cur.close()

    flash("Registered successfully — please login.")
    return redirect(url_for('login'))

@app.route('/login', methods=["GET","POST"])
def login():
    if request.method == 'GET':
        return render_template("login.html")
    email = request.form.get('email','').strip()
    password = request.form.get('password','')
    cur = mysql.connection.cursor()
    cur.execute("SELECT username, password, full_name, role FROM users WHERE email=%s", (email,))
    user = cur.fetchone()
    cur.close()
    if not user:
        flash("User not found")
        return redirect(url_for('login'))

    db_username, db_password, full_name, role = user
    if password != db_password:
        flash("Password incorrect")
        return redirect(url_for('login'))

    session.clear()
    session['username'] = db_username
    session['name'] = full_name
    session['role'] = role
    session['email'] = email
    session['user_marks'] = 0
    session['i'] = 1
    print("SESSION AFTER LOGIN:", dict(session))  # DEBUG
    return redirect(url_for('home'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))
@app.route('/myprofile')
def myprofile():
    if not session.get('username'):
        flash("Please login first")
        return redirect(url_for('login'))
    
    username = session.get('username')
    
    cur = mysql.connection.cursor()
    cur.execute("SELECT username, full_name, email, contact, role FROM users WHERE username = %s", (username,))
    user_data = cur.fetchone()
    
    cur.execute("SELECT marks FROM leaderboard WHERE username = %s", (username,))
    marks_data = cur.fetchone()
    marks = marks_data[0] if marks_data else 0
    
    cur.close()
    
    return render_template("myprofile.html", user=user_data, marks=marks)
# Paper setter login (DB-based or hardcoded fallback)
@app.route('/ps_login', methods=['GET', 'POST'])
def ps_login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        if email == 'ps@admin.com' and password == 'password':
            session['ps'] = 1
            session['role'] = 'admin'  # Added line to give admin access
            flash("Paper Setter logged in successfully as Admin")
            return redirect(url_for('ps_portal'))
        else:
            flash("Invalid Paper Setter login credentials")
            return redirect(url_for('ps_login'))
    return render_template('ps_login.html')

@app.route('/ps_logout')
def ps_logout():
    session.pop('ps', None)
    return redirect(url_for('home'))

@app.route('/student/quizzes')
def student_quizzes():
    # Authorization check
    if not session.get('username') or session.get('role', '').strip() != 'student':
        return "Unauthorized"
    
    cur = mysql.connection.cursor()
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # Find the current active quiz (start_time <= now <= end_time)
    cur.execute("""
        SELECT quiz_id FROM quizzes
        WHERE start_time <= %s AND end_time >= %s
        ORDER BY start_time LIMIT 1
    """, (now_str, now_str))
    active_quiz = cur.fetchone()
    
    if active_quiz:
        cur.close()
        # Redirect the student directly to the instructions for this quiz
        return redirect(url_for('quiz_questions', quiz_id=active_quiz[0]))
    
    # If no active quiz found, show all upcoming quizzes
    cur.execute("SELECT quiz_id, quiz_name, start_time, end_time FROM quizzes WHERE end_time > %s ORDER BY start_time", (now_str,))
    quizzes = cur.fetchall()
    cur.close()
    
    return render_template('student_quizzes.html', quizzes=quizzes)

@app.route('/ps_portal', methods=["GET","POST"])
def ps_portal():
    if session.get('ps') != 1:
        return "Access Denied", 403

    total_Q = count()
    session['q'] = total_Q[0] + 1

    if request.method == 'POST':
        cur = mysql.connection.cursor()
        cur.execute("SELECT COALESCE(MAX(q_no), 0) + 1 FROM questions;")
        q_no = cur.fetchone()[0]
        question = request.form.get('question')
        a = request.form.get('A')
        b = request.form.get('B')
        c = request.form.get('C')
        d = request.form.get('D')
        correct_option = request.form.get('Correct_answer')
        marks = request.form.get('marks') or 1

        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO questions (q_no, question, a, b, c, d, correct_answer, marks) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (q_no, question, a, b, c, d, correct_option, marks)
        )
        mysql.connection.commit()
        cur.close()
        flash("Question added")
        return redirect(url_for('see_questions'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT start_time, end_time FROM test_period ORDER BY id DESC LIMIT 1")
    period = cur.fetchone()
    cur.close()
    return render_template("ps_portal.html", total=total_Q[0]+1, period=period)

@app.route('/see_questions')
def see_questions():
    if session.get('ps') != 1:
        return "Access Denied", 403
    cur = mysql.connection.cursor()
    cur.execute("SELECT q_no, quiz_id, question, a, b, c, d, correct_answer, marks FROM questions ORDER BY q_no")
    data = cur.fetchall()
    cur.close()
    return render_template("see_questions.html", questions=data)

@app.route('/quiz/<int:quiz_id>/edit_question/<int:q_no>', methods=['GET', 'POST'])
def edit_question(quiz_id, q_no):
    if session.get('ps') != 1:
        return "Access Denied", 403
    cur = mysql.connection.cursor()
    if request.method == 'POST':
        # Get updated form data
        question = request.form['question']
        a = request.form['A']
        b = request.form['B']
        c = request.form['C']
        d = request.form['D']
        correct_option = request.form['Correct_answer']
        marks = request.form['marks']
        # Update question
        cur.execute("""
            UPDATE questions
            SET question=%s, a=%s, b=%s, c=%s, d=%s, correct_answer=%s, marks=%s
            WHERE quiz_id=%s AND q_no=%s
        """, (question, a, b, c, d, correct_option, marks, quiz_id, q_no))
        mysql.connection.commit()
        cur.close()
        flash("Question updated.")
        return redirect(url_for('quiz_details', quiz_id=quiz_id))
    else:
        # GET: Show question data in form
        cur.execute("SELECT question, a, b, c, d, correct_answer, marks FROM questions WHERE quiz_id=%s AND q_no=%s", (quiz_id, q_no))
        data = cur.fetchone()
        cur.close()
        if not data:
            flash("Question not found.")
            return redirect(url_for('quiz_details', quiz_id=quiz_id))
        # Render edit form, provide all data
        return render_template('edit_question.html', quiz_id=quiz_id, q_no=q_no,
                               question=data[0], a=data[1], b=data[2],
                               c=data[3], d=data[4], correct_option=data[5], marks=data[6])

@app.route('/quiz/<int:quiz_id>/delete_question/<int:q_no>', methods=['POST','GET'])
def delete_question(quiz_id, q_no):
    if session.get('ps') != 1:
        return "Access Denied", 403
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM questions WHERE q_no=%s", (q_no,))
    mysql.connection.commit()
    cur.close()
    flash("Question deleted")
    return redirect(url_for('see_questions'))

@app.route('/instructions')
def instructions():
    username = session.get('username')
    if not username:
        flash("Please login first")
        return redirect(url_for('login'))

    quiz_id = request.args.get('quiz_id', type=int)
    if not quiz_id:
        flash("Quiz not specified.")
        return redirect(url_for('student_quizzes'))

    # Fetch quiz start and end time
    cur = mysql.connection.cursor()
    cur.execute("SELECT start_time, end_time FROM quizzes WHERE quiz_id = %s", (quiz_id,))
    quiz_time = cur.fetchone()
    if not quiz_time:
        flash("Quiz not found.")
        cur.close()
        return redirect(url_for('student_quizzes'))

    start_time, end_time = quiz_time

    # Count total questions for the quiz
    cur.execute("SELECT COUNT(*) FROM questions WHERE quiz_id = %s", (quiz_id,))
    total_questions = cur.fetchone()[0]
    cur.close()

    # Render the instructions page with data
    return render_template('instructions.html', quiz_id=quiz_id, username=username,
                           start_time=start_time, end_time=end_time, total_questions=total_questions)

@app.route('/next')
def Next():
    if 'current_quiz_id' in session:
        quiz_id = session['current_quiz_id']
        total_Q = count_for_quiz(quiz_id)
        if session.get('i',1) < total_Q:
            session['i'] = session.get('i',1) + 1
        return redirect(url_for('quiz_questions', quiz_id=quiz_id))
    else:
        flash("Invalid navigation or session. Please start a valid quiz.")
        return redirect(url_for('student_quizzes'))

@app.route('/prev')
def prev():
    if 'current_quiz_id' in session:
        quiz_id = session['current_quiz_id']
        if session.get('i',1) > 1:
            session['i'] = session.get('i',1) - 1
        return redirect(url_for('quiz_questions', quiz_id=quiz_id))
    else:
        flash("Invalid navigation or session. Please start a valid quiz.")
        return redirect(url_for('student_quizzes'))
@app.route('/quizzes')
def quizzes():
    cur = mysql.connection.cursor()
    cur.execute("SELECT quiz_id, quiz_name, start_time, end_time FROM quizzes ORDER BY start_time DESC")
    quiz_list = cur.fetchall()
    cur.close()
    now = datetime.now()
    quizzes = []
    for q in quiz_list:
        quizzes.append({
            'id': q[0],
            'name': q[1],
            'start': q[2],
            'end': q[3],
            'can_add': now < q[3]
        })
    return render_template("quizzes.html", quizzes=quizzes)
@app.route('/final_submit')
def final_submit():
    # You need to get the username and calculate marks for the generic session/quiz
    username = session.get('username')
    if not username:
        flash("User session expired, please login again.")
        return redirect(url_for('login'))

    # Logic for score, leaderboard, etc.
    # Example:
    cur = mysql.connection.cursor()
    cur.execute("""SELECT SUM(q.marks)
                   FROM questions q
                   JOIN user_answers ua ON q.q_no = ua.q_no
                   WHERE ua.username = %s AND LOWER(ua.student_answer) = LOWER(q.correct_answer)
                """, (username,))
    total_marks = cur.fetchone()[0] or 0

    # Update leaderboard, etc (generic, not per-quiz)
    cur.execute(
        "INSERT INTO leaderboard (username, marks) VALUES (%s, %s) ON DUPLICATE KEY UPDATE marks=%s",
        (username, total_marks, total_marks)
    )
    mysql.connection.commit()
    cur.close()

    flash(f"You scored {total_marks} marks.")
    cur = mysql.connection.cursor()
    cur.execute("SELECT SUM(marks) FROM questions")
    max_marks = cur.fetchone()[0] or 0
    cur.close()
    return render_template("result.html", total_marks=total_marks, max_marks=max_marks)


@app.route('/create_quiz', methods=['GET', 'POST'])
def create_quiz():
    msg = None
    if request.method == 'POST':
        name = request.form['quiz_name']
        start = request.form['start_time']
        end = request.form['end_time']
        cur = mysql.connection.cursor()
        cur.execute("INSERT INTO quizzes (quiz_name, start_time, end_time) VALUES (%s, %s, %s)", (name, start, end))
        mysql.connection.commit()
        cur.close()
        msg = 'Quiz created successfully.'
    return render_template('create_quiz.html', msg=msg)

@app.route('/quiz/<int:quiz_id>/start')
def take_quiz(quiz_id):
    # Set session variables to track quiz start
    session['current_quiz_id'] = quiz_id
    session['i'] = 1  # question number start
    session['user_marks'] = 0  # reset marks
    # Redirect to quiz question page
    return redirect(url_for('quiz_questions', quiz_id=quiz_id))

@app.route('/quiz/<int:quiz_id>/add_question', methods=['GET', 'POST'])
def add_question(quiz_id):
    # Fetch quiz end time
    cur = mysql.connection.cursor()
    cur.execute("SELECT end_time FROM quizzes WHERE quiz_id = %s", (quiz_id,))
    quiz = cur.fetchone()
    cur.close()
    if quiz:
        end_time = quiz[0]
        now = datetime.now()
        if now >= end_time:
            flash("Cannot add questions: The quiz end time has passed.")
            return redirect(url_for('quizzes'))
    if request.method == 'POST':
        question = request.form['question']
        a = request.form['A']
        b = request.form['B']
        c = request.form['C']
        d = request.form['D']
        correct_option = request.form['Correct_answer']
        marks = request.form['marks']
        cur = mysql.connection.cursor()
        # Get next q_no for this quiz
        cur.execute("SELECT COALESCE(MAX(q_no), 0) + 1 FROM questions WHERE quiz_id=%s", (quiz_id,))
        next_qno = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO questions (quiz_id, q_no, question, a, b, c, d, correct_answer, marks) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (quiz_id, next_qno, question, a, b, c, d, correct_option, marks)
            )
        mysql.connection.commit()
        cur.close()
        flash("Question added")
        return redirect(url_for('add_question', quiz_id=quiz_id))
    return render_template('add_question.html', quiz_id=quiz_id)

@app.route('/quiz/<int:quiz_id>/questions', methods=['GET', 'POST'])
def quiz_questions(quiz_id):
    total_Q = count_for_quiz(quiz_id)  # count questions for this quiz
    
    # Initialize pointer if fresh
    if 'i' not in session or session['i'] < 1:
        session['i'] = 1

    if request.method == 'POST':
        opt = request.form.get('option')

        # Save answer for this question in user_answers for this quiz
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM user_answers WHERE username=%s AND q_no=%s AND quiz_id=%s",
                    (session['username'], session['i'], quiz_id))
        exists = cur.fetchone()
        if not exists:
            cur.execute(
                "INSERT INTO user_answers (username, q_no, student_answer, quiz_id) VALUES (%s, %s, %s, %s)",
                (session['username'], session['i'], opt, quiz_id)
            )
            mysql.connection.commit()
        cur.close()

        # Scoring for this quiz question
        cur = mysql.connection.cursor()
        cur.execute("SELECT correct_answer, marks FROM questions WHERE q_no=%s AND quiz_id=%s", (session['i'], quiz_id))
        x = cur.fetchone()
        cur.close()
        
        if not x:
            flash("Question not found")
            return redirect(url_for('quiz_questions', quiz_id=quiz_id))
        
        k = str(session['i'])
        # Check answers and update session marks
        if not opt:
            flash("Please select an answer before submitting.")
            return redirect(request.url)
        if opt and opt.strip().lower() == x[0].strip().lower() and session.get(k, 0) == 0:
            session['user_marks'] = session.get('user_marks', 0) + x[1]
            session[k] = 1
        elif opt and opt.strip().lower() != x[0].strip().lower() and session.get(k, 0) == 1:
            session['user_marks'] = session.get('user_marks', 0) - x[1]
            session[k] = 0

        # Increment question number
        session['i'] += 1

        # If finished, redirect to final submit route for this quiz
        if session['i'] > total_Q:
            return redirect(url_for('quiz_final_submit', quiz_id=quiz_id))

        # Otherwise, show next question
        s_time, end_time = get_test_times_for_quiz(quiz_id)
        return render_template("question.html", sTime=s_time, eTime=end_time, total_Q=total_Q, quiz_id=quiz_id)

    # GET - show (current) question
    cur = mysql.connection.cursor()
    cur.execute("SELECT q_no, question, a, b, c, d, marks FROM questions WHERE q_no=%s AND quiz_id=%s", (session.get('i', 1), quiz_id))
    data = cur.fetchone()
    cur.close()
    
    if data:
        session['q_no'], session['Q'], session['A'], session['B'], session['C'], session['D'], session['q_mark'] = data

    s_time, end_time = get_test_times_for_quiz(quiz_id)
    return render_template("question.html", sTime=s_time, eTime=end_time, total_Q=total_Q, quiz_id=quiz_id)

@app.route('/quiz/<int:quizid>/details')
def quizdetails(quizid):
    cur = mysql.connection.cursor()
    cur.execute('SELECT quiz_id, quiz_name, start_time, end_time FROM quizzes WHERE quiz_id = %s', (quizid,))
    quiz = cur.fetchone()  # This is the quiz object
    cur.execute('SELECT q_no, question, a, b, c, d, correct_answer, marks FROM questions WHERE quiz_id = %s ORDER BY q_no', (quizid,))
    questions = cur.fetchall()
    cur.execute('SELECT u.full_name, l.username, l.marks FROM quiz_leaderboard l JOIN users u ON l.username = u.username WHERE l.quiz_id = %s ORDER BY l.marks DESC', (quizid,))
    leaderboard = cur.fetchall()
    cur.close()
    return render_template('quiz_details.html', quiz=quiz, questions=questions, leaderboard=leaderboard,quiz_id=quizid)

@app.route('/quiz/<int:quiz_id>/final_submit')
def quiz_final_submit(quiz_id):
    username = session.get('username')
    if not username:
        flash("User session expired, please login again.")
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    # Check if already submitted
    cur.execute("SELECT marks FROM quiz_leaderboard WHERE username = %s AND quiz_id = %s", (username, quiz_id))
    existing_submission = cur.fetchone()
    if existing_submission:
        marks = existing_submission[0]
        cur.close()
        flash("You have already submitted this quiz. Multiple submissions are not allowed.")
        cur2 = mysql.connection.cursor()
        cur2.execute("SELECT SUM(marks) FROM questions WHERE quiz_id=%s", (quiz_id,))
        max_marks = cur2.fetchone()[0] or 0
        cur2.close()
        return render_template("result.html", total_marks=marks, max_marks=max_marks, quiz_id=quiz_id)

    # Calculate marks for first-time submission
    cur.execute("""
        SELECT SUM(q.marks)
        FROM questions q
        JOIN user_answers ua ON q.q_no = ua.q_no AND q.quiz_id = ua.quiz_id
        WHERE ua.username = %s AND ua.quiz_id = %s AND LOWER(ua.student_answer) = LOWER(q.correct_answer)
    """, (username, quiz_id))
    total_marks = cur.fetchone()[0] or 0
    cur.execute(
        "INSERT INTO quiz_leaderboard (username, quiz_id, marks) VALUES (%s, %s, %s)",
        (username, quiz_id, total_marks)
    )
    mysql.connection.commit()
    cur.close()

    flash(f"You scored {total_marks} marks in Quiz {quiz_id}")
    cur = mysql.connection.cursor()
    cur.execute("SELECT SUM(marks) FROM questions WHERE quiz_id=%s", (quiz_id,))
    max_marks = cur.fetchone()[0] or 0
    cur.close()
    return render_template("result.html", total_marks=total_marks, max_marks=max_marks, quiz_id=quiz_id)

@app.route('/results')
def results():
    username = session.get('username')
    if not username:
        return render_template("result.html")
    
    # Get user's marks from leaderboard
    cur = mysql.connection.cursor()
    cur.execute("SELECT marks FROM leaderboard WHERE username = %s", (username,))
    result = cur.fetchone()
    total_marks = result[0] if result else 0
    
    # Get max possible marks
    cur.execute("SELECT SUM(marks) FROM questions")
    max_marks = cur.fetchone()[0] or 0
    cur.close()
    
    return render_template("result.html", total_marks=total_marks, max_marks=max_marks)

@app.route('/downloadleaderboard/<int:quiz_id>')
def download_leaderboard(quiz_id):
    cur = mysql.connection.cursor()
    query = """
    SELECT l.username, l.marks
    FROM quiz_leaderboard l
    WHERE l.quiz_id = %s
    ORDER BY l.marks DESC
"""
    cur.execute(query, (quiz_id,))
    rows = cur.fetchall()
    cur.close()

    df = pd.DataFrame(rows, columns=['Full Name', 'Username', 'Marks'])
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Leaderboard')
    output.seek(0)
    return send_file(output, download_name=f'leaderboard_quiz_{quiz_id}.xlsx', as_attachment=True)

@app.route('/download_leaderboard_details/<int:quiz_id>')
def download_leaderboard_details(quiz_id):
    cur = mysql.connection.cursor()
    query = """
        SELECT u.full_name, u.username, l.marks
        FROM quiz_leaderboard l
        JOIN users u ON l.username = u.username
        WHERE l.quiz_id = %s
        ORDER BY l.marks DESC
    """
    cur.execute(query, (quiz_id,))
    rows = cur.fetchall()
    cur.close()
    print("Rows fetched:", rows)
    df = pd.DataFrame(rows, columns=['Full Name', 'Username', 'Marks'])
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Leaderboard')
    output.seek(0)
    return send_file(output, download_name=f'leaderboard_quiz_{quiz_id}.xlsx', as_attachment=True)

@app.route('/admin')
def admin():
    print("ROLE:", session.get('role'))
    if session.get('role') not in ['admin']:
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT u.full_name, u.username, l.marks
        FROM leaderboard l
        JOIN users u ON l.username = u.username
        ORDER BY l.marks DESC
    """)
    data = cur.fetchall()
    cur.close()
    return render_template("admin.html", leaderboard=data)

@app.route('/reset_lb', methods=['POST'])
def reset_lb():
    cur = mysql.connection.cursor()
    cur.execute("UPDATE leaderboard SET marks = 0")
    mysql.connection.commit()
    cur.close()
    return "Leaderboard has been reset."

@app.route('/set_test_period', methods=['GET', 'POST'])
def set_test_period():
    if session.get('ps') != 1:
        return "Access Denied", 403
    msg = None
    if request.method == 'POST':
        start = request.form.get('start_time')
        end = request.form.get('end_time')
        try:
            if 'T' in start:
                start_dt = datetime.strptime(start, '%Y-%m-%dT%H:%M')
                end_dt = datetime.strptime(end, '%Y-%m-%dT%H:%M')
            else:
                start_dt = datetime.strptime(start, '%Y-%m-%d %H:%M')
                end_dt = datetime.strptime(end, '%Y-%m-%d %H:%M')
            cur = mysql.connection.cursor()
            cur.execute("TRUNCATE TABLE test_period")
            cur.execute("INSERT INTO test_period (start_time, end_time) VALUES (%s, %s)", (start_dt, end_dt))
            mysql.connection.commit()
            cur.close()
            msg = "Test period saved"
        except Exception as e:
            msg = f"Error saving test period: {e}"
    return render_template('set_test_period.html', msg=msg)

if __name__ == '__main__':
    app.run(host="127.0.0.1", port=5000, debug=True)
