from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
from flask_mysqldb import MySQL
import MySQLdb.cursors
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
import re
import os
import csv
from io import StringIO

app = Flask(__name__)
app.secret_key = 'your_secret_key_change_this'


app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'bala1234'
app.config['MYSQL_DB'] = 'student_attendance_db'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)



@app.template_filter('datetimeformat')
def datetimeformat_filter(value, format='%B %d, %Y %I:%M %p'):
    """Format a datetime object to a string."""
    if isinstance(value, str):
        try:
            value = datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
        except:
            return value
    elif isinstance(value, (int, float)):
        value = datetime.fromtimestamp(value)
    
    if isinstance(value, (datetime, date)):
        return value.strftime(format)
    return value

@app.template_filter('timeago')
def timeago_filter(value):
    """Convert datetime to 'time ago' format."""
    if not isinstance(value, datetime):
        return value
    
    now = datetime.now()
    diff = now - value
    
    seconds = diff.total_seconds()
    
    if seconds < 60:
        return "just now"
    elif seconds < 3600:
        minutes = int(seconds / 60)
        return f"{minutes} minute{'s' if minutes > 1 else ''} ago"
    elif seconds < 86400:
        hours = int(seconds / 3600)
        return f"{hours} hour{'s' if hours > 1 else ''} ago"
    else:
        days = int(seconds / 86400)
        return f"{days} day{'s' if days > 1 else ''} ago"


@app.route('/')
@app.route('/login', methods=['GET', 'POST'])
def login():
    message = ''
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        user = cursor.fetchone()
        
        if user and check_password_hash(user['password'], password):
            session['loggedin'] = True
            session['user_id'] = user['user_id']
            session['username'] = user['username']
            session['email'] = user['email']
            session['role'] = user['role']
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            message = 'Invalid email or password!'
    
    return render_template('login.html', message=message)


@app.route('/register', methods=['GET', 'POST'])
def register():
    message = ''
    message_type = ''
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        role = request.form.get('role', 'student')
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        account = cursor.fetchone()
        
        if account:
            message = 'Account already exists with this email!'
            message_type = 'danger'
        elif not re.match(r'[^@]+@[^@]+\.[^@]+', email):
            message = 'Invalid email address!'
            message_type = 'danger'
        elif not re.match(r'[A-Za-z0-9]+', username):
            message = 'Username must contain only characters and numbers!'
            message_type = 'danger'
        elif not username or not password or not email:
            message = 'Please fill out the form!'
            message_type = 'danger'
        elif password != confirm_password:
            message = 'Passwords do not match!'
            message_type = 'danger'
        elif len(password) < 6:
            message = 'Password must be at least 6 characters long!'
            message_type = 'danger'
        else:
            hashed_password = generate_password_hash(password)
            cursor.execute('INSERT INTO users (username, email, password, role) VALUES (%s, %s, %s, %s)', 
                         (username, email, hashed_password, role))
            mysql.connection.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
    
    return render_template('register.html', message=message, message_type=message_type)
@app.route('/dashboard')
def dashboard():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    current_datetime = datetime.now().strftime('%A, %B %d, %Y - %I:%M %p')
    

    cursor.execute('SELECT COUNT(*) as total FROM students')
    total_students = cursor.fetchone()['total']
    
    cursor.execute('SELECT COUNT(*) as total FROM classes')
    total_classes = cursor.fetchone()['total']
    
    today = date.today()
    cursor.execute('SELECT COUNT(*) as total FROM attendance WHERE attendance_date = %s AND status = "Present"', (today,))
    present_today = cursor.fetchone()['total']
    
    cursor.execute('SELECT COUNT(*) as total FROM attendance WHERE attendance_date = %s AND status = "Absent"', (today,))
    absent_today = cursor.fetchone()['total']
    

    cursor.execute('''
        SELECT s.first_name, s.last_name, a.attendance_date, a.status, c.class_name
        FROM attendance a
        JOIN students s ON a.student_id = s.student_id
        JOIN classes c ON a.class_id = c.class_id
        ORDER BY a.created_at DESC
        LIMIT 10
    ''')
    recent_attendance = cursor.fetchall()
    thirty_days_ago = today - timedelta(days=30)
    cursor.execute('''
        SELECT s.first_name, s.last_name, c.class_name,
               ROUND((COUNT(CASE WHEN a.status = 'Present' THEN 1 END) * 100.0 / COUNT(a.attendance_id)), 1) as attendance_percentage
        FROM students s
        LEFT JOIN attendance a ON s.student_id = a.student_id
            AND a.attendance_date BETWEEN %s AND %s
        LEFT JOIN classes c ON s.class_id = c.class_id
        GROUP BY s.student_id
        HAVING COUNT(a.attendance_id) > 0
        ORDER BY attendance_percentage DESC
        LIMIT 4
    ''', (thirty_days_ago, today))
    top_students = cursor.fetchall()
    
    cursor.execute('''
        SELECT c.class_name, c.section,
               COUNT(DISTINCT s.student_id) as total,
               COUNT(CASE WHEN a.status = 'Present' THEN 1 END) as present,
               ROUND((COUNT(CASE WHEN a.status = 'Present' THEN 1 END) * 100.0 / COUNT(DISTINCT s.student_id)), 0) as percentage
        FROM classes c
        LEFT JOIN students s ON c.class_id = s.class_id
        LEFT JOIN attendance a ON s.student_id = a.student_id AND a.attendance_date = %s
        GROUP BY c.class_id
        HAVING total > 0
    ''', (today,))
    class_attendance = cursor.fetchall()
    
    week_ago = today - timedelta(days=6)
    cursor.execute('''
        SELECT DATE(attendance_date) as date,
               SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) as present,
               SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END) as absent,
               SUM(CASE WHEN status = 'Late' THEN 1 ELSE 0 END) as late
        FROM attendance
        WHERE attendance_date BETWEEN %s AND %s
        GROUP BY DATE(attendance_date)
        ORDER BY date
    ''', (week_ago, today))
    weekly_data = cursor.fetchall()
    labels = []
    present_data = []
    absent_data = []
    late_data = []
    data_dict = {row['date']: row for row in weekly_data}
    

    for i in range(7):
        day = week_ago + timedelta(days=i)
        labels.append(day.strftime('%a'))
        
        if day in data_dict:
            present_data.append(data_dict[day]['present'])
            absent_data.append(data_dict[day]['absent'])
            late_data.append(data_dict[day]['late'])
        else:
            present_data.append(0)
            absent_data.append(0)
            late_data.append(0)
    
    weekly_chart_data = {
        'labels': labels,
        'present': present_data,
        'absent': absent_data,
        'late': late_data
    }
    
    return render_template('dashboard.html', 
                         current_datetime=current_datetime,
                         total_students=total_students,
                         total_classes=total_classes,
                         present_today=present_today,
                         absent_today=absent_today,
                         recent_attendance=recent_attendance,
                         top_students=top_students,
                         class_attendance=class_attendance,
                         weekly_chart_data=weekly_chart_data)


@app.route('/students')
def students():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('''
        SELECT s.*, c.class_name, c.section 
        FROM students s
        LEFT JOIN classes c ON s.class_id = c.class_id
        ORDER BY s.student_id DESC
    ''')
    students_list = cursor.fetchall()
    
    cursor.execute('SELECT * FROM classes')
    classes = cursor.fetchall()
    
    return render_template('students.html', students=students_list, classes=classes)


@app.route('/add_student', methods=['POST'])
def add_student():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        roll_number = request.form.get('roll_number')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        class_id = request.form.get('class_id')
        gender = request.form.get('gender')
        dob = request.form.get('dob')
        phone = request.form.get('phone')
        email = request.form.get('email')
        address = request.form.get('address')
        admission_date = request.form.get('admission_date')
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('''
            INSERT INTO students (roll_number, first_name, last_name, class_id, gender, 
                                date_of_birth, phone, email, address, admission_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ''', (roll_number, first_name, last_name, class_id, gender, dob, phone, email, address, admission_date))
        mysql.connection.commit()
        flash('Student added successfully!', 'success')
    
    return redirect(url_for('students'))

@app.route('/attendance', methods=['GET', 'POST'])
def attendance():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT * FROM classes')
    classes = cursor.fetchall()
    
    students_list = []
    selected_class = None
    selected_date = date.today().strftime('%Y-%m-%d')
    
    if request.method == 'POST':
        class_id = request.form.get('class_id')
        attendance_date = request.form.get('attendance_date')
        selected_class = class_id
        selected_date = attendance_date
        
        cursor.execute('''
            SELECT s.*, 
                   COALESCE(a.status, 'Not Marked') as attendance_status,
                   a.attendance_id
            FROM students s
            LEFT JOIN attendance a ON s.student_id = a.student_id 
                AND a.attendance_date = %s
            WHERE s.class_id = %s
            ORDER BY s.roll_number
        ''', (attendance_date, class_id))
        students_list = cursor.fetchall()
    
    return render_template('attendance.html', 
                         classes=classes, 
                         students=students_list,
                         selected_class=selected_class,
                         selected_date=selected_date)


@app.route('/mark_attendance', methods=['POST'])
def mark_attendance():
    if 'loggedin' not in session:
        return jsonify({'success': False, 'message': 'Not authenticated'})
    
    data = request.get_json()
    class_id = data.get('class_id')
    attendance_date = data.get('attendance_date')
    attendance_records = data.get('attendance')
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    for record in attendance_records:
        student_id = record['student_id']
        status = record['status']
        
        cursor.execute('''
            SELECT attendance_id FROM attendance 
            WHERE student_id = %s AND attendance_date = %s
        ''', (student_id, attendance_date))
        existing = cursor.fetchone()
        
        if existing:
            cursor.execute('''
                UPDATE attendance 
                SET status = %s, marked_by = %s
                WHERE attendance_id = %s
            ''', (status, session['user_id'], existing['attendance_id']))
        else:
            cursor.execute('''
                INSERT INTO attendance (student_id, class_id, attendance_date, status, marked_by)
                VALUES (%s, %s, %s, %s, %s)
            ''', (student_id, class_id, attendance_date, status, session['user_id']))
    
    mysql.connection.commit()
    return jsonify({'success': True, 'message': 'Attendance marked successfully!'})


@app.route('/reports')
def reports():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT * FROM classes ORDER BY class_name')
    classes = cursor.fetchall()
    cursor.execute('SELECT * FROM students ORDER BY first_name')
    students = cursor.fetchall()
    return render_template('reports.html', classes=classes, students=students)


@app.route('/get_report', methods=['POST'])
def get_report():
    if 'loggedin' not in session:
        return jsonify({'success': False})
    
    report_type = request.form.get('report_type')
    class_id = request.form.get('class_id')
    student_id = request.form.get('student_id')
    start_date = request.form.get('start_date')
    end_date = request.form.get('end_date')
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    if report_type == 'class':
        cursor.execute('''
            SELECT s.roll_number, s.first_name, s.last_name,
                   COUNT(CASE WHEN a.status = 'Present' THEN 1 END) as present,
                   COUNT(CASE WHEN a.status = 'Absent' THEN 1 END) as absent,
                   COUNT(CASE WHEN a.status = 'Late' THEN 1 END) as late,
                   COUNT(CASE WHEN a.status = 'Half Day' THEN 1 END) as half_day,
                   COUNT(a.attendance_id) as total_days
            FROM students s
            LEFT JOIN attendance a ON s.student_id = a.student_id
                AND a.attendance_date BETWEEN %s AND %s
            WHERE s.class_id = %s
            GROUP BY s.student_id
            ORDER BY s.roll_number
        ''', (start_date, end_date, class_id))
        
    elif report_type == 'student':
        cursor.execute('''
            SELECT a.attendance_date, a.status, c.class_name
            FROM attendance a
            JOIN classes c ON a.class_id = c.class_id
            WHERE a.student_id = %s 
                AND a.attendance_date BETWEEN %s AND %s
            ORDER BY a.attendance_date DESC
        ''', (student_id, start_date, end_date))
    
    report_data = cursor.fetchall()
    return jsonify({'success': True, 'data': report_data})

@app.route('/get_student/<int:student_id>')
def get_student(student_id):
    if 'loggedin' not in session:
        return jsonify({'success': False})
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('''
        SELECT s.*, c.class_name, c.section 
        FROM students s
        LEFT JOIN classes c ON s.class_id = c.class_id
        WHERE s.student_id = %s
    ''', (student_id,))
    student = cursor.fetchone()
    
    if student:

        if student['date_of_birth']:
            student['date_of_birth'] = student['date_of_birth'].strftime('%Y-%m-%d')
        if student['admission_date']:
            student['admission_date'] = student['admission_date'].strftime('%Y-%m-%d')
        return jsonify({'success': True, 'data': student})
    return jsonify({'success': False})


@app.route('/update_student/<int:student_id>', methods=['POST'])
def update_student(student_id):
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        roll_number = request.form.get('roll_number')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        class_id = request.form.get('class_id')
        gender = request.form.get('gender')
        dob = request.form.get('dob')
        phone = request.form.get('phone')
        email = request.form.get('email')
        address = request.form.get('address')
        admission_date = request.form.get('admission_date')
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('''
            UPDATE students 
            SET roll_number = %s, first_name = %s, last_name = %s, class_id = %s,
                gender = %s, date_of_birth = %s, phone = %s, email = %s,
                address = %s, admission_date = %s
            WHERE student_id = %s
        ''', (roll_number, first_name, last_name, class_id, gender, dob, phone, 
              email, address, admission_date, student_id))
        mysql.connection.commit()
        flash('Student updated successfully!', 'success')
    
    return redirect(url_for('students'))

@app.route('/delete_student/<int:student_id>', methods=['POST'])
def delete_student(student_id):
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    cursor.execute('SELECT COUNT(*) as count FROM attendance WHERE student_id = %s', (student_id,))
    result = cursor.fetchone()
    
    if result['count'] > 0:
        flash(f'Cannot delete student! Has {result["count"]} attendance record(s).', 'danger')
    else:
        cursor.execute('DELETE FROM students WHERE student_id = %s', (student_id,))
        mysql.connection.commit()
        flash('Student deleted successfully!', 'success')
    
    return redirect(url_for('students'))


@app.route('/export_report', methods=['POST'])
def export_report():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    report_type = request.form.get('report_type')
    class_id = request.form.get('class_id')
    start_date = request.form.get('start_date')
    end_date = request.form.get('end_date')
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    cursor.execute('''
        SELECT s.roll_number, s.first_name, s.last_name,
               COUNT(CASE WHEN a.status = 'Present' THEN 1 END) as present,
               COUNT(CASE WHEN a.status = 'Absent' THEN 1 END) as absent,
               COUNT(CASE WHEN a.status = 'Late' THEN 1 END) as late,
               COUNT(a.attendance_id) as total_days
        FROM students s
        LEFT JOIN attendance a ON s.student_id = a.student_id
            AND a.attendance_date BETWEEN %s AND %s
        WHERE s.class_id = %s
        GROUP BY s.student_id
        ORDER BY s.roll_number
    ''', (start_date, end_date, class_id))
    
    data = cursor.fetchall()
    
  
    si = StringIO()
    writer = csv.writer(si)
    writer.writerow(['Roll Number', 'First Name', 'Last Name', 'Present', 'Absent', 'Late', 'Total Days', 'Attendance %'])
    
    for row in data:
        attendance_percentage = (row['present'] / row['total_days'] * 100) if row['total_days'] > 0 else 0
        writer.writerow([
            row['roll_number'],
            row['first_name'],
            row['last_name'],
            row['present'],
            row['absent'],
            row['late'],
            row['total_days'],
            f"{attendance_percentage:.2f}%"
        ])
    
    output = si.getvalue()
    si.close()
    
    response = Response(output, mimetype='text/csv')
    response.headers['Content-Disposition'] = f'attachment; filename=attendance_report_{start_date}_to_{end_date}.csv'
    
    return response

@app.route('/classes')
def classes():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cursor.execute('''
        SELECT c.*, COUNT(s.student_id) as student_count
        FROM classes c
        LEFT JOIN students s ON c.class_id = s.class_id
        GROUP BY c.class_id
        ORDER BY c.class_name, c.section
    ''')
    classes_list = cursor.fetchall()
    
    return render_template('classes.html', classes=classes_list)

@app.route('/add_class', methods=['POST'])
def add_class():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        class_name = request.form.get('class_name')
        section = request.form.get('section')
        teacher_name = request.form.get('teacher_name') 
        academic_year = request.form.get('academic_year')
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        
        cursor.execute('SELECT * FROM classes WHERE class_name = %s AND section = %s', 
                      (class_name, section))
        existing = cursor.fetchone()
        
        if existing:
            flash('Class with this name and section already exists!', 'danger')
        else:
            cursor.execute('''
                INSERT INTO classes (class_name, section, teacher_name, academic_year)
                VALUES (%s, %s, %s, %s)
            ''', (class_name, section, teacher_name, academic_year))
            mysql.connection.commit()
            flash('Class added successfully!', 'success')
    
    return redirect(url_for('classes'))


@app.route('/update_class/<int:class_id>', methods=['POST'])
def update_class(class_id):
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        class_name = request.form.get('class_name')
        section = request.form.get('section')
        teacher_name = request.form.get('teacher_name') 
        academic_year = request.form.get('academic_year')
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('''
            UPDATE classes 
            SET class_name = %s, section = %s, teacher_name = %s, academic_year = %s
            WHERE class_id = %s
        ''', (class_name, section, teacher_name, academic_year, class_id))
        mysql.connection.commit()
        flash('Class updated successfully!', 'success')
    
    return redirect(url_for('classes'))


@app.route('/delete_class/<int:class_id>', methods=['POST'])
def delete_class(class_id):
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT COUNT(*) as count FROM students WHERE class_id = %s', (class_id,))
    result = cursor.fetchone()
    
    if result['count'] > 0:
        flash(f'Cannot delete class! It has {result["count"]} student(s) enrolled.', 'danger')
    else:
        cursor.execute('DELETE FROM classes WHERE class_id = %s', (class_id,))
        mysql.connection.commit()
        flash('Class deleted successfully!', 'success')
    
    return redirect(url_for('classes'))


@app.route('/get_class/<int:class_id>')
def get_class(class_id):
    if 'loggedin' not in session:
        return jsonify({'success': False})
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT * FROM classes WHERE class_id = %s', (class_id,))
    class_data = cursor.fetchone()
    
    if class_data:
        return jsonify({'success': True, 'data': class_data})
    return jsonify({'success': False})


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True,port=9000)
