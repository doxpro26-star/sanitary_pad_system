"""
Main routes for the Student Face Detection application.
"""
import os
import uuid
import base64
import time
from threading import Lock
from datetime import datetime
from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from werkzeug.utils import secure_filename

from app.face_detection import FaceDetector
from app.student_db import StudentDatabase
from app.dispenser_store import DispenserStore
from app.mailer import send_pads_empty_alert

main_bp = Blueprint('main', __name__)

# Initialize components
face_detector = FaceDetector()
student_db = StudentDatabase()
dispenser_store = DispenserStore()

# Thread-safe ESP32 dispenser trigger state
_dispenser_lock = Lock()
_dispenser_state = {
    'pending_trigger': False,
    'duration_sec': 10,
    'user_id': None,
    'user_name': None,
    'triggered_at': 0.0,
    'last_esp32_poll': 0.0,
}

def allowed_file(filename, allowed_extensions):
    """Check if file extension is allowed."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions

@main_bp.route('/')
def index():
    """Render the main page with photo upload interface."""
    students = student_db.get_all_students()
    return render_template('index.html', students=students)

@main_bp.route('/upload', methods=['POST'])
def upload_photo():
    """Handle photo upload and face detection."""
    if 'photo' not in request.files:
        return jsonify({'success': False, 'error': 'No photo uploaded'}), 400
    
    file = request.files['photo']
    
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename, current_app.config['ALLOWED_EXTENSIONS']):
        return jsonify({'success': False, 'error': 'Invalid file type. Allowed: PNG, JPG, JPEG, GIF, WebP'}), 400
    
    try:
        # Generate unique filename
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"{uuid.uuid4().hex}.{ext}"
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        
        # Save the uploaded file
        file.save(filepath)
        
        # Perform face detection and recognition
        result = face_detector.detect_and_recognize(filepath, student_db)
        processed_path = result.processed_image_path
        image_data_url = None

        if processed_path and os.path.exists(processed_path):
            mime = 'image/png' if ext == 'png' else 'image/jpeg'
            with open(processed_path, 'rb') as img_file:
                encoded = base64.b64encode(img_file.read()).decode('ascii')
            image_data_url = f"data:{mime};base64,{encoded}"
            result.processed_image_path = None

        # Queue ESP32 motor dispense & record Pay-Later ledger entry if verified user is detected and stock is available
        verified_users = [s for s in result.recognized_students if s.get('student_id')]
        dispenser_triggered = False
        pay_later_txn = None
        stock_empty = not dispenser_store.get_stock_state().get('pads_available', True)
        if verified_users and not stock_empty:
            primary_user = verified_users[0]
            duration_sec = int(os.environ.get('RELAY_DURATION_SEC', 10))
            pay_later_txn = dispenser_store.record_face_pay_later(
                primary_user.get('student_id'),
                primary_user.get('name', 'Registered User')
            )
            with _dispenser_lock:
                _dispenser_state['pending_trigger'] = True
                _dispenser_state['duration_sec'] = duration_sec
                _dispenser_state['user_id'] = primary_user.get('student_id')
                _dispenser_state['user_name'] = primary_user.get('name')
                _dispenser_state['triggered_at'] = time.time()
            dispenser_triggered = True

        return jsonify({
            'success': True,
            'result': result,
            'image_data_url': image_data_url,
            'dispenser_triggered': dispenser_triggered,
            'stock_empty': stock_empty,
            'pay_later_txn': pay_later_txn
        })

    except Exception as e:
        # Log the error (in production, use proper logging)
        print(f"Error processing photo: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to process photo. Please try again.'}), 500
    finally:
        for temp_path in (filepath, locals().get('processed_path')):
            if temp_path and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

@main_bp.route('/api/students', methods=['GET'])
def get_students():
    """API endpoint to get all students."""
    students = student_db.get_all_students()
    return jsonify({'students': students})

@main_bp.route('/api/students', methods=['POST'])
def add_student():
    """API endpoint to add a new student with reference photo."""
    if 'name' not in request.form or 'student_id' not in request.form:
        return jsonify({'success': False, 'error': 'Missing required fields: name, student_id'}), 400
    
    if 'reference_photo' not in request.files:
        return jsonify({'success': False, 'error': 'Reference photo required'}), 400
    
    file = request.files['reference_photo']
    
    if not allowed_file(file.filename, current_app.config['ALLOWED_EXTENSIONS']):
        return jsonify({'success': False, 'error': 'Invalid file type'}), 400
    
    try:
        name = request.form['name'].strip()
        student_id = request.form['student_id'].strip()
        
        if not name or not student_id:
            return jsonify({'success': False, 'error': 'Name and student ID cannot be empty'}), 400
        
        # Save reference photo
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"student_{student_id}.{ext}"
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], 'references', filename)
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        file.save(filepath)
        
        # Add student to database
        student_db.add_student(student_id, name, filepath)
        
        return jsonify({
            'success': True,
            'student': {
                'id': student_id,
                'name': name,
                'photo_url': url_for('static', filename=f'uploads/references/{filename}')
            }
        })
        
    except Exception as e:
        print(f"Error adding student: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to add student'}), 500

@main_bp.route('/api/students/<student_id>', methods=['DELETE'])
def delete_student(student_id):
    """API endpoint to delete a student."""
    try:
        student_db.delete_student(student_id)
        return jsonify({'success': True})
    except Exception as e:
        print(f"Error deleting student: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to delete student'}), 500


@main_bp.route('/api/train', methods=['POST'])
def train_model():
    """API endpoint to manually train/re-train the face recognition model."""
    try:
        # Force retrain from student database
        success = face_detector.train_from_student_db(student_db)
        
        if success:
            student_count = len(face_detector.label_map)
            face_count = sum(1 for _ in face_detector.label_map)
            return jsonify({
                'success': True,
                'message': f'Model trained successfully with {student_count} students',
                'students_trained': student_count,
                'faces_trained': face_count
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Training failed. No valid faces found in student photos.',
                'students_trained': 0
            }), 400
            
    except Exception as e:
        print(f"Error training model: {str(e)}")
        return jsonify({'success': False, 'error': f'Training failed: {str(e)}'}), 500


@main_bp.route('/api/train/status', methods=['GET'])
def train_status():
    """API endpoint to get current training status."""
    student_count = len(face_detector.label_map)
    students = student_db.get_all_students()
    
    return jsonify({
        'model_trained': student_count > 0,
        'students_in_model': student_count,
        'total_students': len(students),
        'students': [
            {'id': s['id'], 'name': s['name'], 'has_photo': bool(s.get('photo_path'))}
            for s in students
        ]
    })


SECRET_ENROLL_SLUG = os.environ.get('SECRET_ENROLL_SLUG', 'secret-studio-9x4k').strip('/')


@main_bp.route(f'/{SECRET_ENROLL_SLUG}', methods=['GET'])
def secret_enroll_page():
    """Hidden studio page to collect face samples and train new students."""
    return render_template('secret_enroll.html')


@main_bp.route('/api/secret/collect-train', methods=['POST'])
def secret_collect_and_train():
    """Collect multiple face samples for a student via Haar cascade and train LBPH."""
    name = (request.form.get('name') or '').strip()
    student_id = secure_filename((request.form.get('student_id') or '').strip())
    files = request.files.getlist('photos')

    if not name or not student_id:
        return jsonify({'success': False, 'error': 'Name and Student ID are required.'}), 400

    if not files or all(f.filename == '' for f in files):
        return jsonify({'success': False, 'error': 'Please capture or upload at least one face photo.'}), 400

    student_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'references', student_id)
    os.makedirs(student_dir, exist_ok=True)

    saved_valid_paths = []
    skipped = 0

    for idx, file in enumerate(files, start=1):
        if not file or not file.filename:
            continue
        if not allowed_file(file.filename, current_app.config['ALLOWED_EXTENSIONS']):
            skipped += 1
            continue

        ext = file.filename.rsplit('.', 1)[1].lower()
        sample_name = f"sample_{uuid.uuid4().hex[:8]}_{idx}.{ext}"
        sample_path = os.path.join(student_dir, sample_name)
        file.save(sample_path)

        # Verify Haar cascade detects a face in this sample
        img = face_detector._load_image_with_exif(sample_path)
        if img is None:
            os.remove(sample_path)
            skipped += 1
            continue

        import cv2
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        detected = face_detector._detect_faces_gray(gray)
        if len(detected) == 0:
            os.remove(sample_path)
            skipped += 1
            continue

        saved_valid_paths.append(sample_path)

    if not saved_valid_paths:
        return jsonify({
            'success': False,
            'error': 'No faces detected by Haar cascade in the provided photos. Try brighter, front-facing shots.'
        }), 400

    # Register/update student pointing to first valid sample in their folder
    student_db.add_student(student_id, name, saved_valid_paths[0])

    # Train LBPH recognizer across all enrolled students & samples
    trained = face_detector.train_from_student_db(student_db)
    if not trained:
        return jsonify({
            'success': False,
            'error': 'Samples saved, but model training failed.'
        }), 500

    return jsonify({
        'success': True,
        'faces_collected': len(saved_valid_paths),
        'skipped': skipped,
        'students_trained': len(face_detector.label_map),
        'message': f'Collected {len(saved_valid_paths)} face sample(s) for {name} and trained model!'
    })


@main_bp.route('/api/dispenser/poll', methods=['GET'])
def dispenser_poll():
    """Polled by ESP32 over Wi-Fi; returns and consumes a pending 10s relay trigger."""
    expected_key = os.environ.get('ESP32_API_KEY', '').strip()
    provided_key = (request.args.get('key') or request.headers.get('X-API-Key') or '').strip()
    if expected_key and provided_key != expected_key:
        return jsonify({'error': 'Unauthorized'}), 401

    now = time.time()
    ir_empty_param = request.args.get('ir_empty')
    if ir_empty_param in ('0', '1'):
        dispenser_store.update_stock_state(pads_available=(ir_empty_param == '0'))

    with _dispenser_lock:
        _dispenser_state['last_esp32_poll'] = now
        is_fresh = (now - _dispenser_state['triggered_at']) <= 30.0
        if _dispenser_state['pending_trigger'] and is_fresh:
            payload = {
                'trigger': True,
                'duration_sec': _dispenser_state['duration_sec'],
                'user_id': _dispenser_state['user_id'],
                'user_name': _dispenser_state['user_name'],
            }
            _dispenser_state['pending_trigger'] = False
            return jsonify(payload)

        _dispenser_state['pending_trigger'] = False
        return jsonify({'trigger': False, 'duration_sec': 0})


@main_bp.route('/api/dispenser/status', methods=['GET'])
def dispenser_status():
    """Check whether ESP32 has polled recently, stock status, and if a trigger is pending."""
    now = time.time()
    ir_empty_param = request.args.get('ir_empty')
    if ir_empty_param in ('0', '1'):
        dispenser_store.update_stock_state(pads_available=(ir_empty_param == '0'))

    with _dispenser_lock:
        last_poll = _dispenser_state['last_esp32_poll']
        pending = _dispenser_state['pending_trigger']
    return jsonify({
        'esp32_online': (now - last_poll) <= 10.0 if last_poll > 0 else False,
        'seconds_since_last_poll': round(now - last_poll, 1) if last_poll > 0 else None,
        'pending_trigger': pending,
        'stock': dispenser_store.get_stock_state(),
    })


def _check_esp32_key():
    expected_key = os.environ.get('ESP32_API_KEY', '').strip()
    if not expected_key:
        return True
    provided = (request.args.get('key') or request.headers.get('X-API-Key') or '').strip()
    return provided == expected_key


@main_bp.route('/api/dispenser/coin-event', methods=['POST'])
def dispenser_coin_event():
    """Record a pad dispensed via Rs. 5 or Rs. 10 coin from the ESP32."""
    if not _check_esp32_key():
        return jsonify({'error': 'Unauthorized'}), 401

    payload = request.get_json(silent=True) or {}
    amount = float(payload.get('amount', 5.0))
    machine_id = str(payload.get('machine_id', 'DISPENSER-01'))
    txn = dispenser_store.record_coin_dispense(amount=amount, machine_id=machine_id)
    return jsonify({'success': True, 'transaction': txn})


@main_bp.route('/api/dispenser/stock-alert', methods=['POST'])
def dispenser_stock_alert():
    """Receive IR sensor stock state from ESP32 and send SMTP mail if empty for 10 min."""
    if not _check_esp32_key():
        return jsonify({'error': 'Unauthorized'}), 401

    payload = request.get_json(silent=True) or {}
    is_empty = bool(payload.get('empty', False))
    machine_id = str(payload.get('machine_id', 'DISPENSER-01'))

    current_stock = dispenser_store.get_stock_state()
    if not is_empty:
        updated = dispenser_store.update_stock_state(pads_available=True, alert_sent=False, machine_id=machine_id)
        return jsonify({'success': True, 'stock': updated, 'email_sent': False})

    # Pads are empty for >= 10 minutes
    email_sent = False
    email_msg = 'Alert already sent'
    if not current_stock.get('alert_sent'):
        recipient = dispenser_store.get_alert_email()
        email_sent, email_msg = send_pads_empty_alert(recipient_email=recipient, machine_id=machine_id)

    updated = dispenser_store.update_stock_state(
        pads_available=False,
        alert_sent=bool(email_sent or current_stock.get('alert_sent')),
        machine_id=machine_id
    )
    return jsonify({
        'success': True,
        'stock': updated,
        'email_sent': email_sent,
        'email_message': email_msg
    })


@main_bp.route('/api/dispenser/dashboard', methods=['GET'])
def dispenser_dashboard():
    """Return live dispenser status, stock, pay-later dues, and recent transactions."""
    now = time.time()
    ir_empty_param = request.args.get('ir_empty')
    if ir_empty_param in ('0', '1'):
        dispenser_store.update_stock_state(pads_available=(ir_empty_param == '0'))

    with _dispenser_lock:
        last_poll = _dispenser_state['last_esp32_poll']
    return jsonify({
        'esp32_online': (now - last_poll) <= 10.0 if last_poll > 0 else False,
        'stock': dispenser_store.get_stock_state(),
        'pay_later_dues': dispenser_store.get_pay_later_summary(),
        'recent_transactions': dispenser_store.get_recent_transactions(limit=15),
        'alert_email': dispenser_store.get_alert_email(),
    })


@main_bp.route('/api/dispenser/settle/<user_id>', methods=['POST'])
def dispenser_settle(user_id):
    """Mark all pending pay-later dues for a user as paid."""
    settled = dispenser_store.settle_user_dues(user_id)
    return jsonify({'success': True, 'settled_count': settled})


@main_bp.route('/api/dispenser/alert-email', methods=['POST'])
def dispenser_alert_email():
    """Update the assigned alert email and optionally send a test SMTP email."""
    payload = request.get_json(silent=True) or {}
    email = (payload.get('email') or '').strip()
    send_test = bool(payload.get('test', False))

    if email:
        dispenser_store.set_alert_email(email)

    test_result = None
    if send_test:
        target = email or dispenser_store.get_alert_email()
        ok, msg = send_pads_empty_alert(recipient_email=target)
        test_result = {'sent': ok, 'message': msg}

    return jsonify({
        'success': True,
        'alert_email': dispenser_store.get_alert_email(),
        'test_result': test_result
    })


# Import current_app for config access
from flask import current_app