"""
Face Detection and Recognition Module using OpenCV Haar Cascades.
Provides face detection and basic face recognition for student identification.
"""
import cv2
import numpy as np
import os
import pickle
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass

@dataclass
class DetectionResult:
    """Result of face detection and recognition."""
    faces_detected: int
    recognized_students: List[Dict]
    unknown_faces: int
    processed_image_path: Optional[str] = None
    error: Optional[str] = None

class FaceDetector:
    """
    Face detector using Haar cascades with basic face recognition.
    Uses LBPH (Local Binary Patterns Histograms) for face recognition.
    """
    
    def __init__(self, cascade_path: str = None, model_path: str = None):
        """
        Initialize the face detector.
        
        Args:
            cascade_path: Path to Haar cascade XML file
            model_path: Path to trained LBPH model file
        """
        # Load Haar cascade for face detection
        if cascade_path is None:
            # Use OpenCV's built-in frontal face cascade
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        
        if self.face_cascade.empty():
            raise ValueError(f"Failed to load Haar cascade from {cascade_path}")
        
        # Initialize LBPH face recognizer
        self.recognizer = cv2.face.LBPHFaceRecognizer_create()
        
        # Load trained model if exists
        self.model_path = model_path or os.path.join(
            os.path.dirname(__file__), 'models', 'face_recognizer.yml'
        )
        self.labels_path = os.path.join(
            os.path.dirname(__file__), 'models', 'labels.pkl'
        )
        self.student_info_path = os.path.join(
            os.path.dirname(__file__), 'models', 'student_info.pkl'
        )
        
        self.label_map = {}  # label_id -> student_id
        self.student_info = {}  # student_id -> {name, photo_path}
        
        self._load_model()
    
    def _load_model(self):
        """Load trained model, label map, and student info if they exist."""
        if os.path.exists(self.model_path) and os.path.exists(self.labels_path):
            try:
                self.recognizer.read(self.model_path)
                with open(self.labels_path, 'rb') as f:
                    self.label_map = pickle.load(f)
                
                # Load student info (names, etc.)
                if os.path.exists(self.student_info_path):
                    with open(self.student_info_path, 'rb') as f:
                        self.student_info = pickle.load(f)
                
                print(f"Loaded trained model with {len(self.label_map)} labels")
            except Exception as e:
                print(f"Warning: Could not load model: {e}")
        else:
            print("No trained model found. Recognition will not work until trained.")
    
    def _save_model(self):
        """Save trained model, label map, and student info."""
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        self.recognizer.write(self.model_path)
        with open(self.labels_path, 'wb') as f:
            pickle.dump(self.label_map, f)
        with open(self.student_info_path, 'wb') as f:
            pickle.dump(self.student_info, f)
    
    def train_from_student_db(self, student_db) -> bool:
        """
        Train the face recognizer from student database.
        
        Args:
            student_db: StudentDatabase instance
            
        Returns:
            True if training successful, False otherwise
        """
        faces = []
        labels = []
        label_id = 0
        self.label_map = {}
        
        students = student_db.get_all_students()
        
        for student in students:
            photo_path = student.get('photo_path')
            if not photo_path or not os.path.exists(photo_path):
                continue
            
            # Load and preprocess image
            img = cv2.imread(photo_path)
            if img is None:
                continue
            
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # Detect face in reference photo
            detected_faces = self.face_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50)
            )
            
            if len(detected_faces) == 0:
                print(f"No face detected in reference photo for student {student['id']}")
                continue
            
            # Use the first (largest) face
            x, y, w, h = max(detected_faces, key=lambda f: f[2] * f[3])
            face_roi = gray[y:y+h, x:x+w]
            
            # Resize to standard size for training
            face_roi = cv2.resize(face_roi, (200, 200))
            
            # Apply histogram equalization (same as capture_faces.py)
            face_roi = cv2.equalizeHist(face_roi)
            
            faces.append(face_roi)
            labels.append(label_id)
            self.label_map[label_id] = student['id']
            self.student_info[student['id']] = {
                'name': student['name'],
                'photo_path': photo_path
            }
            label_id += 1
        
        if len(faces) == 0:
            print("No valid training faces found")
            return False
        
        # Train the recognizer
        self.recognizer.train(faces, np.array(labels))
        self._save_model()
        print(f"Trained model with {len(faces)} faces from {len(self.label_map)} students")
        return True
    
    def detect_and_recognize(self, image_path: str, student_db) -> DetectionResult:
        """
        Detect faces in image and recognize students.
        
        Args:
            image_path: Path to uploaded image
            student_db: StudentDatabase instance
            
        Returns:
            DetectionResult with detection and recognition info
        """
        # Try training if model not loaded yet; still detect faces even if no students are enrolled
        if not self.label_map:
            self.train_from_student_db(student_db)
        
        has_trained_model = bool(self.label_map)
        
        # Load image
        img = cv2.imread(image_path)
        if img is None:
            return DetectionResult(
                faces_detected=0,
                recognized_students=[],
                unknown_faces=0,
                error="Could not load image"
            )
        
        # Resize oversized images (e.g. high-MP phone photos) to prevent worker timeout/OOM
        max_dim = 1200
        h_orig, w_orig = img.shape[:2]
        if max(h_orig, w_orig) > max_dim:
            scale = max_dim / float(max(h_orig, w_orig))
            img = cv2.resize(img, (int(w_orig * scale), int(h_orig * scale)), interpolation=cv2.INTER_AREA)
        
        # Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Detect faces (primary pass, then relaxed equalized fallback)
        faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(50, 50),
            flags=cv2.CASCADE_SCALE_IMAGE
        )
        if len(faces) == 0:
            eq_gray = cv2.equalizeHist(gray)
            faces = self.face_cascade.detectMultiScale(
                eq_gray,
                scaleFactor=1.05,
                minNeighbors=3,
                minSize=(30, 30),
                flags=cv2.CASCADE_SCALE_IMAGE
            )
        
        recognized_students = []
        unknown_count = 0
        
        # Process each detected face
        for (x, y, w, h) in faces:
            if has_trained_model:
                # Extract face ROI
                face_roi = gray[y:y+h, x:x+w]
                face_roi = cv2.resize(face_roi, (200, 200))
                face_roi = cv2.equalizeHist(face_roi)
                
                # Recognize face
                label_id, confidence = self.recognizer.predict(face_roi)
            else:
                label_id, confidence = -1, 100.0
            
            # LBPH confidence: lower is better (0 = perfect match)
            # Threshold of 50: confidence < 50 is recognized, >= 50 is unidentified
            confidence_threshold = 50
            
            if has_trained_model and confidence < confidence_threshold and label_id in self.label_map:
                student_id = self.label_map[label_id]
                student_info = self.student_info.get(student_id, {})
                
                recognized_students.append({
                    'student_id': student_id,
                    'name': student_info.get('name', 'Unknown'),
                    'confidence': round(100 - confidence, 1),
                    'bbox': {'x': int(x), 'y': int(y), 'width': int(w), 'height': int(h)}
                })
            else:
                unknown_count += 1
                recognized_students.append({
                    'student_id': None,
                    'name': 'Unidentified Student',
                    'confidence': round(max(0, 100 - confidence), 1),
                    'bbox': {'x': int(x), 'y': int(y), 'width': int(w), 'height': int(h)}
                })
            
            # Draw rectangle and label on image
            color = (0, 255, 0) if confidence < confidence_threshold else (0, 0, 255)
            cv2.rectangle(img, (x, y), (x+w, y+h), color, 2)
            
            label_text = recognized_students[-1]['name']
            conf_text = f"{recognized_students[-1]['confidence']}%"
            cv2.putText(img, f"{label_text} ({conf_text})", (x, y-10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        
        # Save processed image
        output_filename = f"processed_{os.path.basename(image_path)}"
        output_path = os.path.join(os.path.dirname(image_path), output_filename)
        cv2.imwrite(output_path, img)
        
        return DetectionResult(
            faces_detected=len(faces),
            recognized_students=recognized_students,
            unknown_faces=unknown_count,
            processed_image_path=output_path
        )
    
    def detect_faces_only(self, image_path: str) -> List[Dict]:
        """
        Detect faces without recognition (for testing/debugging).
        
        Args:
            image_path: Path to image
            
        Returns:
            List of face bounding boxes
        """
        img = cv2.imread(image_path)
        if img is None:
            return []
        
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50)
        )
        
        return [{'x': int(x), 'y': int(y), 'width': int(w), 'height': int(h)} for (x, y, w, h) in faces]


# Convenience function for direct usage
def create_detector() -> FaceDetector:
    """Create and return a configured FaceDetector instance."""
    return FaceDetector()