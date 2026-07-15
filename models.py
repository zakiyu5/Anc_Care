# models.py
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, timedelta

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(50), default='midwife')  # midwife, nurse, doctor, admin
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    patients = db.relationship('Patient', backref='created_by', lazy=True)
    appointments = db.relationship('Appointment', backref='created_by', lazy=True)
    messages = db.relationship('Message', backref='sent_by', lazy=True)

class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    national_id = db.Column(db.String(20))
    address = db.Column(db.String(200))
    gestational_age = db.Column(db.Integer)  # in weeks
    edd = db.Column(db.Date)  # Expected Date of Delivery
    gravidity = db.Column(db.Integer, default=1)
    parity = db.Column(db.Integer, default=0)
    next_of_kin_name = db.Column(db.String(100))
    next_of_kin_phone = db.Column(db.String(20))
    risk_level = db.Column(db.String(20), default='Low')  # Low, Moderate, High
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    appointments = db.relationship('Appointment', backref='patient', lazy=True, cascade='all, delete-orphan')
    risk_assessments = db.relationship('RiskAssessment', backref='patient', lazy=True, cascade='all, delete-orphan')
    messages = db.relationship('Message', backref='patient', lazy=True, cascade='all, delete-orphan')
    reminders = db.relationship('Reminder', backref='patient', lazy=True, cascade='all, delete-orphan')

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    appointment_date = db.Column(db.Date, nullable=False)
    appointment_time = db.Column(db.String(20), nullable=False)
    clinic_location = db.Column(db.String(100), default='Maternity Clinic')
    assigned_midwife = db.Column(db.String(100))
    visit_number = db.Column(db.Integer)
    status = db.Column(db.String(20), default='Scheduled')  # Scheduled, Completed, Missed, Cancelled
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class RiskAssessment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    maternal_age = db.Column(db.Boolean, default=False)
    previous_complications = db.Column(db.Boolean, default=False)
    high_blood_pressure = db.Column(db.Boolean, default=False)
    diabetes = db.Column(db.Boolean, default=False)
    multiple_pregnancy = db.Column(db.Boolean, default=False)
    previous_cesarean = db.Column(db.Boolean, default=False)
    severe_anemia = db.Column(db.Boolean, default=False)
    history_miscarriage = db.Column(db.Boolean, default=False)
    risk_level = db.Column(db.String(20), default='Low')
    assessed_date = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.Text)

class Reminder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointment.id'), nullable=False)
    reminder_type = db.Column(db.String(20))  # 7_days, 3_days, 1_day, today
    message = db.Column(db.Text)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_sent = db.Column(db.Boolean, default=False)

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    sent_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    subject = db.Column(db.String(200))
    content = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class EducationContent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)