from datetime import date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

STATUSES = ['Applied', 'Under Review', 'Shortlisted',
            'Interview Scheduled', 'Selected', 'Rejected']

def get_db():
    return mysql.connector.connect(
        host=app.config['DB_HOST'],
        user=app.config['DB_USER'],
        password=app.config['DB_PASSWORD'],
        database=app.config['DB_NAME']
    )

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to continue.', 'warning')
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped

@app.route('/')
def home():
    return redirect(url_for('dashboard') if 'user_id' in session else url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        if not name or not email or len(password) < 8:
            flash('Enter your name, a valid email, and a password with at least 8 characters.', 'danger')
            return render_template('register.html')
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO users (name,email,password_hash) VALUES (%s,%s,%s)",
                        (name, email, generate_password_hash(password)))
            conn.commit()
            flash('Account created. Please log in.', 'success')
            return redirect(url_for('login'))
        except Error:
            flash('That email may already be registered. Please try another.', 'danger')
        finally:
            cur.close()
            conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        conn = get_db()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        cur.close()
        conn.close()
        if user and check_password_hash(user['password_hash'], password):
            session.clear()
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            return redirect(url_for('dashboard'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT COUNT(*) AS total,
        SUM(status='Applied') AS applied,
        SUM(status='Under Review') AS under_review,
        SUM(status='Shortlisted') AS shortlisted,
        SUM(status='Interview Scheduled') AS interview_scheduled,
        SUM(status='Selected') AS selected_count,
        SUM(status='Rejected') AS rejected
        FROM applications WHERE user_id=%s
    """, (session['user_id'],))
    stats = cur.fetchone()
    cur.execute("""
        SELECT a.id, a.company_name, a.job_title, a.status, a.applied_date,
               MIN(i.interview_date) AS next_interview
        FROM applications a
        LEFT JOIN interviews i ON i.application_id=a.id
            AND i.interview_date >= NOW()
        WHERE a.user_id=%s
        GROUP BY a.id, a.company_name, a.job_title, a.status, a.applied_date
        ORDER BY a.created_at DESC LIMIT 6
    """, (session['user_id'],))
    recent = cur.fetchall()
    cur.execute("""
        SELECT i.interview_date, i.interview_type, a.company_name, a.job_title
        FROM interviews i JOIN applications a ON a.id=i.application_id
        WHERE a.user_id=%s AND i.interview_date >= NOW()
        ORDER BY i.interview_date LIMIT 5
    """, (session['user_id'],))
    upcoming = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('dashboard.html', stats=stats, recent=recent, upcoming=upcoming)

@app.route('/applications')
@login_required
def applications():
    search = request.args.get('search', '').strip()
    status = request.args.get('status', '').strip()
    query = """SELECT * FROM applications WHERE user_id=%s"""
    params = [session['user_id']]
    if search:
        query += " AND (company_name LIKE %s OR job_title LIKE %s)"
        params.extend([f"%{search}%", f"%{search}%"])
    if status in STATUSES:
        query += " AND status=%s"
        params.append(status)
    query += " ORDER BY applied_date DESC, id DESC"
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute(query, tuple(params))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('applications.html', applications=rows, statuses=STATUSES,
                           search=search, selected_status=status)

def save_application(form, user_id, application_id=None):
    company = form.get('company_name', '').strip()
    title = form.get('job_title', '').strip()
    applied = form.get('applied_date') or date.today().isoformat()
    status = form.get('status', 'Applied')
    if not company or not title or status not in STATUSES:
        raise ValueError("Company, job title, and a valid status are required.")
    values = (company, title, form.get('job_location', '').strip(),
              form.get('job_type', '').strip(), form.get('job_link', '').strip(),
              applied, status, form.get('notes', '').strip())
    conn = get_db()
    cur = conn.cursor()
    if application_id:
        cur.execute("""UPDATE applications SET company_name=%s, job_title=%s,
            job_location=%s, job_type=%s, job_link=%s, applied_date=%s,
            status=%s, notes=%s WHERE id=%s AND user_id=%s""",
            values + (application_id, user_id))
    else:
        cur.execute("""INSERT INTO applications
            (company_name,job_title,job_location,job_type,job_link,applied_date,status,notes,user_id)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""", values + (user_id,))
    conn.commit()
    cur.close()
    conn.close()

@app.route('/applications/add', methods=['GET', 'POST'])
@login_required
def add_application():
    if request.method == 'POST':
        try:
            save_application(request.form, session['user_id'])
            flash('Application added successfully.', 'success')
            return redirect(url_for('applications'))
        except (ValueError, Error) as exc:
            flash(str(exc), 'danger')
    return render_template('add_application.html', statuses=STATUSES, application=None)

@app.route('/applications/edit/<int:application_id>', methods=['GET', 'POST'])
@login_required
def edit_application(application_id):
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM applications WHERE id=%s AND user_id=%s",
                (application_id, session['user_id']))
    application = cur.fetchone()
    cur.close()
    conn.close()
    if not application:
        flash('Application not found.', 'danger')
        return redirect(url_for('applications'))
    if request.method == 'POST':
        try:
            save_application(request.form, session['user_id'], application_id)
            flash('Application updated.', 'success')
            return redirect(url_for('applications'))
        except (ValueError, Error) as exc:
            flash(str(exc), 'danger')
    return render_template('edit_application.html', statuses=STATUSES, application=application)

@app.route('/applications/delete/<int:application_id>', methods=['POST'])
@login_required
def delete_application(application_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM applications WHERE id=%s AND user_id=%s",
                (application_id, session['user_id']))
    conn.commit()
    deleted = cur.rowcount
    cur.close()
    conn.close()
    flash('Application deleted.' if deleted else 'Application not found.', 'success' if deleted else 'warning')
    return redirect(url_for('applications'))

@app.route('/interviews', methods=['GET', 'POST'])
@login_required
def interviews():
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    if request.method == 'POST':
        app_id = request.form.get('application_id')
        interview_date = request.form.get('interview_date')
        if not app_id or not interview_date:
            flash('Choose an application and interview date.', 'danger')
        else:
            cur.execute("SELECT id FROM applications WHERE id=%s AND user_id=%s",
                        (app_id, session['user_id']))
            owned = cur.fetchone()
            if owned:
                cur.execute("""INSERT INTO interviews
                    (application_id,interview_date,interview_type,meeting_link,notes)
                    VALUES (%s,%s,%s,%s,%s)""",
                    (app_id, interview_date, request.form.get('interview_type'),
                     request.form.get('meeting_link'), request.form.get('notes')))
                conn.commit()
                flash('Interview saved.', 'success')
            else:
                flash('Please select one of your own applications.', 'danger')
    cur.execute("SELECT id,company_name,job_title FROM applications WHERE user_id=%s ORDER BY company_name",
                (session['user_id'],))
    choices = cur.fetchall()
    cur.execute("""SELECT i.*, a.company_name, a.job_title FROM interviews i
        JOIN applications a ON a.id=i.application_id
        WHERE a.user_id=%s ORDER BY i.interview_date DESC""", (session['user_id'],))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('interviews.html', choices=choices, interviews=rows)

if __name__ == '__main__':
    app.run(debug=True)
