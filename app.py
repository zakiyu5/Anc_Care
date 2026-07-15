# app.py
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, Response
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from flask_bcrypt import Bcrypt
from models import db, User, Patient, Appointment, RiskAssessment, Reminder, Message, EducationContent
from datetime import datetime, timedelta
import csv
from io import StringIO
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'anc-connect-secret-key-2026')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///anc_connect.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'warning'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ========== CONTEXT PROCESSOR ==========
@app.context_processor
def inject_info():
    return {
        'app_name': 'ANC Connect',
        'hospital_name': 'Mbarara Regional Referral Hospital',
        'current_year': datetime.now().year,
        'now': datetime.now()
    }

# ========== DATABASE INIT ==========
def init_db():
    with app.app_context():
        db.create_all()
        
        # Create default admin
        if not User.query.filter_by(username='admin').first():
            hashed = bcrypt.generate_password_hash('admin123').decode('utf-8')
            admin = User(username='admin', email='admin@ancconnect.com', password_hash=hashed, role='admin')
            db.session.add(admin)
            db.session.commit()
            print("Admin created: admin / admin123")
        
        # Create default education content
        if not EducationContent.query.first():
            contents = [
                ('Importance of Early ANC Attendance', 'General', 'Early attendance helps detect complications early...'),
                ('Healthy Nutrition During Pregnancy', 'Nutrition', 'Eat iron-rich foods like spinach, beans...'),
                ('Pregnancy Danger Signs', 'Danger Signs', 'Seek immediate care if you experience...'),
                ('Birth Preparedness', 'Delivery', 'Prepare a birth plan including...'),
                ('Exclusive Breastfeeding', 'Postnatal', 'Breastfeeding benefits include...'),
                ('Family Planning After Delivery', 'Postnatal', 'Discuss family planning options...'),
            ]
            for title, category, content in contents:
                edu = EducationContent(title=title, category=category, content=content)
                db.session.add(edu)
            db.session.commit()
            print("Default education content created.")

init_db()

# ========== HELPER FUNCTIONS ==========
def generate_patient_id():
    """Generate a unique patient ID."""
    last = Patient.query.order_by(Patient.id.desc()).first()
    if last:
        num = int(last.patient_id[3:]) + 1
    else:
        num = 1
    return f'ANC{num:06d}'

def generate_reminders(appointment):
    """Generate reminders for an appointment."""
    reminder_days = [7, 3, 1, 0]
    messages = {
        7: f"Your ANC appointment is in 7 days on {appointment.appointment_date.strftime('%Y-%m-%d')} at {appointment.appointment_time}.",
        3: f"Reminder: Your ANC appointment is in 3 days on {appointment.appointment_date.strftime('%Y-%m-%d')} at {appointment.appointment_time}.",
        1: f"Tomorrow is your ANC appointment on {appointment.appointment_date.strftime('%Y-%m-%d')} at {appointment.appointment_time}. Please come prepared.",
        0: f"Today is your ANC appointment at {appointment.appointment_time}. Please attend your clinic visit on time."
    }
    
    for days, message in messages.items():
        reminder = Reminder(
            patient_id=appointment.patient_id,
            appointment_id=appointment.id,
            reminder_type=f'{days}_days' if days > 0 else 'today',
            message=message,
            is_sent=False
        )
        db.session.add(reminder)
    db.session.commit()

# ========== ROUTES ==========

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form.get('username')).first()
        if user and bcrypt.check_password_hash(user.password_hash, request.form.get('password')):
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid username or password', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'midwife')
        
        if User.query.filter_by(username=username).first():
            flash('Username already taken', 'danger')
        elif User.query.filter_by(email=email).first():
            flash('Email already registered', 'danger')
        else:
            hashed = bcrypt.generate_password_hash(password).decode('utf-8')
            user = User(username=username, email=email, password_hash=hashed, role=role)
            db.session.add(user)
            db.session.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    # Key metrics
    total_patients = Patient.query.filter_by(is_active=True).count()
    high_risk = Patient.query.filter_by(risk_level='High').count()
    today = datetime.now().date()
    today_appointments = Appointment.query.filter_by(appointment_date=today, status='Scheduled').count()
    missed_appointments = Appointment.query.filter_by(status='Missed').count()
    
    # Recent patients
    recent_patients = Patient.query.order_by(Patient.created_at.desc()).limit(5).all()
    
    # Today's appointments
    upcoming = Appointment.query.filter(
        Appointment.appointment_date >= today,
        Appointment.status == 'Scheduled'
    ).order_by(Appointment.appointment_date).limit(5).all()
    
    # Recent messages
    recent_messages = Message.query.filter_by(is_read=False).order_by(Message.created_at.desc()).limit(5).all()
    
    return render_template('dashboard.html',
                           total_patients=total_patients,
                           high_risk=high_risk,
                           today_appointments=today_appointments,
                           missed_appointments=missed_appointments,
                           recent_patients=recent_patients,
                           upcoming=upcoming,
                           recent_messages=recent_messages)

@app.route('/patients')
@login_required
def patients():
    patients = Patient.query.order_by(Patient.created_at.desc()).all()
    return render_template('patients.html', patients=patients)

@app.route('/patient/new', methods=['GET', 'POST'])
@login_required
def new_patient():
    if request.method == 'POST':
        try:
            patient = Patient(
                patient_id=generate_patient_id(),
                name=request.form.get('name'),
                age=int(request.form.get('age')),
                phone=request.form.get('phone'),
                national_id=request.form.get('national_id'),
                address=request.form.get('address'),
                gestational_age=int(request.form.get('gestational_age')),
                edd=datetime.strptime(request.form.get('edd'), '%Y-%m-%d') if request.form.get('edd') else None,
                gravidity=int(request.form.get('gravidity', 1)),
                parity=int(request.form.get('parity', 0)),
                next_of_kin_name=request.form.get('next_of_kin_name'),
                next_of_kin_phone=request.form.get('next_of_kin_phone'),
                created_by_id=current_user.id
            )
            db.session.add(patient)
            db.session.commit()
            flash(f'Patient registered! ID: {patient.patient_id}', 'success')
            return redirect(url_for('patient_detail', patient_id=patient.id))
        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
    return render_template('patient_form.html')

@app.route('/patient/<int:patient_id>')
@login_required
def patient_detail(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    appointments = Appointment.query.filter_by(patient_id=patient_id).order_by(Appointment.appointment_date.desc()).all()
    risk_assessments = RiskAssessment.query.filter_by(patient_id=patient_id).order_by(RiskAssessment.assessed_date.desc()).all()
    messages = Message.query.filter_by(patient_id=patient_id).order_by(Message.created_at.desc()).all()
    reminders = Reminder.query.filter_by(patient_id=patient_id).order_by(Reminder.sent_at.desc()).all()
    return render_template('patient_detail.html',
                           patient=patient,
                           appointments=appointments,
                           risk_assessments=risk_assessments,
                           messages=messages,
                           reminders=reminders)

@app.route('/appointments')
@login_required
def appointments():
    appointments = Appointment.query.filter_by(status='Scheduled').order_by(Appointment.appointment_date).all()
    return render_template('appointments.html', appointments=appointments)

@app.route('/appointment/schedule/<int:patient_id>', methods=['GET', 'POST'])
@login_required
def schedule_appointment(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    if request.method == 'POST':
        appointment = Appointment(
            patient_id=patient_id,
            appointment_date=datetime.strptime(request.form.get('appointment_date'), '%Y-%m-%d').date(),
            appointment_time=request.form.get('appointment_time'),
            clinic_location=request.form.get('clinic_location', 'Maternity Clinic'),
            assigned_midwife=request.form.get('assigned_midwife'),
            notes=request.form.get('notes'),
            created_by_id=current_user.id
        )
        db.session.add(appointment)
        db.session.commit()
        
        # Generate reminders
        generate_reminders(appointment)
        
        flash('Appointment scheduled! Reminders will be sent automatically.', 'success')
        return redirect(url_for('patient_detail', patient_id=patient_id))
    
    return render_template('schedule_appointment.html', patient=patient)

@app.route('/appointment/<int:appointment_id>/complete', methods=['POST'])
@login_required
def complete_appointment(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    appointment.status = 'Completed'
    db.session.commit()
    flash('Appointment marked as completed.', 'success')
    return redirect(url_for('patient_detail', patient_id=appointment.patient_id))

@app.route('/appointment/<int:appointment_id>/miss', methods=['POST'])
@login_required
def miss_appointment(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    appointment.status = 'Missed'
    db.session.commit()
    flash('Appointment marked as missed.', 'warning')
    return redirect(url_for('patient_detail', patient_id=appointment.patient_id))

@app.route('/appointment/<int:appointment_id>/cancel', methods=['POST'])
@login_required
def cancel_appointment(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    appointment.status = 'Cancelled'
    db.session.commit()
    flash('Appointment cancelled.', 'info')
    return redirect(url_for('patient_detail', patient_id=appointment.patient_id))

@app.route('/risk-assessment/<int:patient_id>', methods=['GET', 'POST'])
@login_required
def risk_assessment(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    if request.method == 'POST':
        risk = RiskAssessment(
            patient_id=patient_id,
            maternal_age=bool(request.form.get('maternal_age')),
            previous_complications=bool(request.form.get('previous_complications')),
            high_blood_pressure=bool(request.form.get('high_blood_pressure')),
            diabetes=bool(request.form.get('diabetes')),
            multiple_pregnancy=bool(request.form.get('multiple_pregnancy')),
            previous_cesarean=bool(request.form.get('previous_cesarean')),
            severe_anemia=bool(request.form.get('severe_anemia')),
            history_miscarriage=bool(request.form.get('history_miscarriage')),
            notes=request.form.get('notes')
        )
        
        # Calculate risk level
        risk_count = sum([
            risk.maternal_age,
            risk.previous_complications,
            risk.high_blood_pressure,
            risk.diabetes,
            risk.multiple_pregnancy,
            risk.previous_cesarean,
            risk.severe_anemia,
            risk.history_miscarriage
        ])
        
        if risk_count >= 4:
            risk.risk_level = 'High'
        elif risk_count >= 2:
            risk.risk_level = 'Moderate'
        else:
            risk.risk_level = 'Low'
        
        # Update patient risk level
        patient.risk_level = risk.risk_level
        
        db.session.add(risk)
        db.session.commit()
        flash(f'Risk assessment completed. Risk level: {risk.risk_level}', 'success')
        return redirect(url_for('patient_detail', patient_id=patient_id))
    
    return render_template('risk_assessment.html', patient=patient)

@app.route('/reminders')
@login_required
def reminders():
    reminders = Reminder.query.filter_by(is_sent=False).order_by(Reminder.sent_at.desc()).all()
    return render_template('reminders.html', reminders=reminders)

@app.route('/reminders/send-all', methods=['POST'])
@login_required
def send_all_reminders():
    reminders = Reminder.query.filter_by(is_sent=False).all()
    for reminder in reminders:
        reminder.is_sent = True
    db.session.commit()
    flash(f'Sent {len(reminders)} reminders.', 'success')
    return redirect(url_for('reminders'))

@app.route('/education')
@login_required
def education():
    contents = EducationContent.query.all()
    categories = db.session.query(EducationContent.category).distinct().all()
    return render_template('education.html', contents=contents, categories=categories)

@app.route('/communication')
@login_required
def communication():
    messages = Message.query.order_by(Message.created_at.desc()).limit(20).all()
    patients = Patient.query.filter_by(is_active=True).all()
    return render_template('communication.html', messages=messages, patients=patients)

@app.route('/communication/send', methods=['POST'])
@login_required
def send_message():
    patient_id = request.form.get('patient_id')
    subject = request.form.get('subject')
    content = request.form.get('content')
    
    message = Message(
        patient_id=int(patient_id),
        sent_by_id=current_user.id,
        subject=subject,
        content=content
    )
    db.session.add(message)
    db.session.commit()
    flash('Message sent successfully.', 'success')
    return redirect(url_for('communication'))

@app.route('/emergency')
@login_required
def emergency():
    return render_template('emergency.html')

@app.route('/reports')
@login_required
def reports():
    total = Patient.query.filter_by(is_active=True).count()
    high_risk = Patient.query.filter_by(risk_level='High').count()
    scheduled = Appointment.query.filter_by(status='Scheduled').count()
    completed = Appointment.query.filter_by(status='Completed').count()
    missed = Appointment.query.filter_by(status='Missed').count()
    
    # Monthly trend
    from sqlalchemy import func
    monthly = db.session.query(
        func.strftime('%Y-%m', Appointment.created_at).label('month'),
        func.count(Appointment.id).label('count')
    ).group_by('month').order_by('month').limit(6).all()
    
    return render_template('reports.html',
                           total=total,
                           high_risk=high_risk,
                           scheduled=scheduled,
                           completed=completed,
                           missed=missed,
                           monthly_data=monthly)

@app.route('/reports/export/csv')
@login_required
def export_reports_csv():
    patients = Patient.query.all()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'Name', 'Age', 'Phone', 'Gestational Age', 'Risk Level', 'Registered'])
    for p in patients:
        writer.writerow([
            p.patient_id, p.name, p.age, p.phone,
            p.gestational_age, p.risk_level,
            p.created_at.strftime('%Y-%m-%d')
        ])
    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=anc_connect_report.csv'}
    )

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5103)