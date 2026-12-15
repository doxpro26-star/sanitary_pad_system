#!/usr/bin/env python3
"""
Standalone Face Recognition Training Script
Run this BEFORE starting the Flask UI to pre-train the model from reference photos.

Usage:
    python train_faces.py                    # Train from students.json
    python train_faces.py --data-dir path    # Train from folder of images
    python train_faces.py --list             # List current trained labels
    python train_faces.py --reset            # Reset/clear trained model
"""
import argparse
import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.face_detection import FaceDetector
from app.student_db import StudentDatabase


def train_from_database(detector: FaceDetector, db: StudentDatabase) -> bool:
    """Train model from student database."""
    print("=" * 60)
    print("Training from Student Database")
    print("=" * 60)
    
    students = db.get_all_students()
    
    if not students:
        print("No students found in database.")
        print("Add students via the UI or use --data-dir to train from folder.")
        return False
    
    print(f"Found {len(students)} student(s) in database:")
    for s in students:
        photo_exists = "[OK]" if os.path.exists(s['photo_path']) else "[NO]"
        print(f"  {photo_exists} {s['id']}: {s['name']} ({s['photo_path']})")
    
    print("\nTraining model...")
    success = detector.train_from_student_db(db)
    
    if success:
        print("\n[OK] Training completed successfully!")
        print(f"  Model saved to: {detector.model_path}")
        print(f"  Labels saved to: {detector.labels_path}")
    else:
        print("\n[FAIL] Training failed - no valid faces found in reference photos")
    
    return success


def train_from_folder(detector: FaceDetector, data_dir: Path) -> bool:
    """Train model from a folder of images organized by student ID."""
    print("=" * 60)
    print(f"Training from Folder: {data_dir}")
    print("=" * 60)
    
    if not data_dir.exists():
        print(f"Error: Directory not found: {data_dir}")
        return False
    
    # Expected structure: data_dir/student_id/image.jpg
    student_dirs = [d for d in data_dir.iterdir() if d.is_dir()]
    
    if not student_dirs:
        print("No student folders found.")
        print("Expected structure: data_dir/STUDENT_ID/*.jpg")
        return False
    
    # Temporarily replace label_map and student_info
    original_label_map = detector.label_map.copy()
    original_student_info = detector.student_info.copy()
    
    faces = []
    labels = []
    label_id = 0
    new_label_map = {}
    new_student_info = {}
    
    for student_dir in student_dirs:
        student_id = student_dir.name
        print(f"\nProcessing student: {student_id}")
        
        # Find image files
        image_files = list(student_dir.glob("*.jpg")) + \
                      list(student_dir.glob("*.jpeg")) + \
                      list(student_dir.glob("*.png")) + \
                      list(student_dir.glob("*.webp"))
        
        if not image_files:
            print(f"  No images found in {student_dir}")
            continue
        
        student_faces = 0
        for img_path in image_files:
            img = detector.face_cascade.detectMultiScale.__self__  # Access via face_cascade
            import cv2
            img_data = cv2.imread(str(img_path))
            if img_data is None:
                print(f"  [FAIL] Could not read: {img_path.name}")
                continue
            
            gray = cv2.cvtColor(img_data, cv2.COLOR_BGR2GRAY)
            detected = detector.face_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50)
            )
            
            if len(detected) == 0:
                print(f"  [FAIL] No face detected in: {img_path.name}")
                continue
            
            # Use largest face
            x, y, w, h = max(detected, key=lambda f: f[2] * f[3])
            face_roi = gray[y:y+h, x:x+w]
            face_roi = cv2.resize(face_roi, (200, 200))
            
            # Apply histogram equalization (matching capture_faces.py)
            face_roi = cv2.equalizeHist(face_roi)
            
            faces.append(face_roi)
            labels.append(label_id)
            student_faces += 1
            print(f"  [OK] Face detected in: {img_path.name} (confidence area: {w}x{h})")
        
        if student_faces > 0:
            new_label_map[label_id] = student_id
            new_student_info[student_id] = {
                'name': student_id.replace('_', ' ').title(),
                'photo_path': str(image_files[0])
            }
            label_id += 1
        else:
            print(f"  [FAIL] No valid faces for {student_id}")
    
    if len(faces) == 0:
        print("\n[FAIL] No valid training faces found in any folder")
        return False
    
    # Train
    print(f"\nTraining with {len(faces)} faces from {len(new_label_map)} students...")
    import numpy as np
    detector.recognizer.train(faces, np.array(labels))
    
    # Update detector state
    detector.label_map = new_label_map
    detector.student_info = new_student_info
    detector._save_model()
    
    print("\n[OK] Training completed successfully!")
    print(f"  Model saved to: {detector.model_path}")
    print(f"  Labels saved to: {detector.labels_path}")
    print("\nTrained labels:")
    for lid, sid in new_label_map.items():
        print(f"  {lid}: {sid} ({new_student_info[sid]['name']})")
    
    return True


def list_trained_labels(detector: FaceDetector):
    """List currently trained labels."""
    print("=" * 60)
    print("Currently Trained Labels")
    print("=" * 60)
    
    if not detector.label_map:
        print("No trained model found.")
        print("Run training first: python train_faces.py")
        return
    
    print(f"Model: {detector.model_path}")
    print(f"Labels: {detector.labels_path}")
    print(f"\n{len(detector.label_map)} label(s) trained:\n")
    
    for label_id, student_id in sorted(detector.label_map.items()):
        info = detector.student_info.get(student_id, {})
        name = info.get('name', 'Unknown')
        photo = info.get('photo_path', 'N/A')
        print(f"  Label {label_id}: {student_id} - {name}")
        print(f"    Photo: {photo}")


def reset_model(detector: FaceDetector):
    """Reset/clear the trained model."""
    print("=" * 60)
    print("Resetting Trained Model")
    print("=" * 60)
    
    files_removed = 0
    for path in [detector.model_path, detector.labels_path]:
        if os.path.exists(path):
            os.remove(path)
            print(f"Removed: {path}")
            files_removed += 1
    
    if files_removed == 0:
        print("No model files found to remove.")
    else:
        print(f"\n[OK] Removed {files_removed} model file(s)")
    
    # Reset in-memory state
    detector.label_map = {}
    detector.student_info = {}
    print("[OK] In-memory state cleared")


def main():
    parser = argparse.ArgumentParser(
        description="Train face recognition model for Student Face Detection",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python train_faces.py                    # Train from students.json database
  python train_faces.py --data-dir ./faces # Train from folder structure
  python train_faces.py --list             # Show current trained labels
  python train_faces.py --reset            # Clear trained model

Folder structure for --data-dir:
  faces/
    STU001/
      photo1.jpg
      photo2.jpg
    STU002/
      photo1.png
        """
    )
    
    parser.add_argument(
        '--data-dir', '-d',
        type=Path,
        help='Directory containing student folders with reference photos'
    )
    parser.add_argument(
        '--list', '-l',
        action='store_true',
        help='List currently trained labels and exit'
    )
    parser.add_argument(
        '--reset', '-r',
        action='store_true',
        help='Reset/clear the trained model and exit'
    )
    parser.add_argument(
        '--db-path',
        type=Path,
        default=None,
        help='Path to students.json database (default: app/models/students.json)'
    )
    
    args = parser.parse_args()
    
    # Initialize detector
    try:
        detector = FaceDetector()
    except Exception as e:
        print(f"Error initializing face detector: {e}")
        sys.exit(1)
    
    # Handle list/reset commands
    if args.list:
        list_trained_labels(detector)
        return
    
    if args.reset:
        reset_model(detector)
        return
    
    # Initialize database
    if args.db_path:
        db = StudentDatabase(str(args.db_path))
    else:
        db = StudentDatabase()
    
    # Train
    success = False
    if args.data_dir:
        success = train_from_folder(detector, args.data_dir)
    else:
        success = train_from_database(detector, db)
    
    if not success:
        sys.exit(1)
    
    # Show final labels
    print()
    list_trained_labels(detector)


if __name__ == '__main__':
    main()