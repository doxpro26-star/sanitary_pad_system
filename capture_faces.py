#!/usr/bin/env python3
"""
Secure Webcam Face Capture for Student Registration
Runs completely offline - no web UI needed.
Captures 50 images per student for robust training.

Usage:
    python capture_faces.py              # Interactive mode
    python capture_faces.py --id STU001 --name "John Doe" --count 50
    python capture_faces.py --list       # Show captured students
    python capture_faces.py --train      # Train after capture
"""
import argparse
import os
import sys
import time
from pathlib import Path
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

import cv2
import numpy as np


class FaceCapture:
    def __init__(self, output_dir: Path = None, img_size: tuple = (200, 200)):
        self.output_dir = output_dir or Path("training_faces")
        self.img_size = img_size
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        
        if self.face_cascade.empty():
            raise RuntimeError("Failed to load Haar cascade")
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def capture_student(self, student_id: str, name: str, count: int = 50, 
                        camera_index: int = 0, preview: bool = True) -> bool:
        """
        Capture faces from webcam for a student.
        
        Args:
            student_id: Unique student identifier
            name: Student's full name
            count: Number of images to capture
            camera_index: Camera device index (0 = default)
            preview: Show preview window
            
        Returns:
            True if successful
        """
        # Sanitize inputs
        student_id = self._sanitize_id(student_id)
        name = self._sanitize_name(name)
        
        if not student_id:
            print("Error: Invalid student ID")
            return False
        
        # Create student directory
        student_dir = self.output_dir / student_id
        student_dir.mkdir(exist_ok=True)
        
        # Count existing images
        existing = list(student_dir.glob("*.jpg"))
        start_num = len(existing) + 1
        
        print(f"\n{'='*60}")
        print(f"CAPTURING FACES FOR: {name} ({student_id})")
        print(f"Target: {count} images | Starting from: #{start_num}")
        print(f"Output: {student_dir}")
        print(f"{'='*60}")
        print("\nInstructions:")
        print("  - Position face in the green rectangle")
        print("  - Vary angle slightly (left/right/up/down)")
        print("  - Press 'q' to quit early")
        print("  - Press SPACE to capture manually")
        print("  - Auto-captures when face is stable")
        print()
        
        # Open camera
        cap = cv2.VideoCapture(camera_index)
        
        if not cap.isOpened():
            print(f"Error: Could not open camera {camera_index}")
            print("Try: python capture_faces.py --camera 1")
            return False
        
        # Set camera properties
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)
        
        captured = 0
        last_capture_time = 0
        min_capture_interval = 0.3  # seconds between auto-captures
        face_stable_frames = 0
        required_stable_frames = 3  # frames face must be stable
        
        print("Starting capture in 3 seconds... Get ready!")
        for i in range(3, 0, -1):
            print(f"  {i}...")
            time.sleep(1)
        print("GO!\n")
        
        while captured < count:
            ret, frame = cap.read()
            if not ret:
                print("Error: Failed to read frame")
                break
            
            # Mirror for natural feel
            frame = cv2.flip(frame, 1)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # Detect faces
            faces = self.face_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=5, 
                minSize=(80, 80), flags=cv2.CASCADE_SCALE_IMAGE
            )
            
            # Draw UI
            display_frame = frame.copy()
            h, w = display_frame.shape[:2]
            
            # Center guide rectangle
            guide_w, guide_h = 250, 250
            guide_x = (w - guide_w) // 2
            guide_y = (h - guide_h) // 2
            
            # Progress bar
            progress = captured / count
            bar_w = int(400 * progress)
            cv2.rectangle(display_frame, (100, 50), (100 + bar_w, 70), (0, 255, 0), -1)
            cv2.rectangle(display_frame, (100, 50), (500, 70), (255, 255, 255), 2)
            
            # Info text
            cv2.putText(display_frame, f"{name} ({student_id})", (100, 35),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.putText(display_frame, f"Captured: {captured}/{count}", (100, 90),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            best_face = None
            best_area = 0
            
            for (x, y, fw, fh) in faces:
                area = fw * fh
                if area > best_area:
                    best_area = area
                    best_face = (x, y, fw, fh)
                
                # Draw all detected faces
                color = (0, 255, 0) if area > 10000 else (0, 165, 255)
                cv2.rectangle(display_frame, (x, y), (x+fw, y+fh), color, 2)
            
            # Draw guide rectangle
            cv2.rectangle(display_frame, (guide_x, guide_y), 
                         (guide_x + guide_w, guide_y + guide_h), (255, 0, 0), 2)
            cv2.putText(display_frame, "Align face here", (guide_x, guide_y - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
            
            # Check if face is well-positioned and stable
            auto_capture = False
            if best_face:
                x, y, fw, fh = best_face
                
                # Check if face is in guide area and large enough
                face_center_x = x + fw // 2
                face_center_y = y + fh // 2
                guide_center_x = guide_x + guide_w // 2
                guide_center_y = guide_y + guide_h // 2
                
                dx = abs(face_center_x - guide_center_x)
                dy = abs(face_center_y - guide_center_y)
                
                in_guide = dx < guide_w * 0.3 and dy < guide_h * 0.3
                large_enough = fw > 120 and fh > 120
                
                if in_guide and large_enough:
                    face_stable_frames += 1
                    cv2.putText(display_frame, "HOLD STILL...", (guide_x, guide_y + guide_h + 25),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    
                    if face_stable_frames >= required_stable_frames:
                        current_time = time.time()
                        if current_time - last_capture_time > min_capture_interval:
                            auto_capture = True
                else:
                    face_stable_frames = 0
            
            # Capture logic
            should_capture = auto_capture
            
            if preview:
                cv2.imshow('Face Capture - Press Q to quit, SPACE for manual', display_frame)
                key = cv2.waitKey(1) & 0xFF
                
                if key == ord('q'):
                    print("\nCapture stopped by user.")
                    break
                elif key == ord(' '):  # SPACE for manual capture
                    should_capture = True
            else:
                # Non-interactive: small delay
                time.sleep(0.03)
            
            if should_capture and best_face:
                x, y, fw, fh = best_face
                
                # Add padding
                pad = int(0.2 * max(fw, fh))
                x1 = max(0, x - pad)
                y1 = max(0, y - pad)
                x2 = min(w, x + fw + pad)
                y2 = min(h, y + fh + pad)
                
                face_img = gray[y1:y2, x1:x2]
                face_img = cv2.resize(face_img, self.img_size)
                
                # Enhance contrast
                face_img = cv2.equalizeHist(face_img)
                
                # Save
                filename = f"{student_id}_{start_num + captured:03d}.jpg"
                filepath = student_dir / filename
                cv2.imwrite(str(filepath), face_img)
                
                captured += 1
                last_capture_time = time.time()
                face_stable_frames = 0
                
                # Flash effect
                if preview:
                    cv2.rectangle(display_frame, (0, 0), (w, h), (0, 255, 0), 10)
                    cv2.imshow('Face Capture', display_frame)
                    cv2.waitKey(50)
                
                print(f"  [{captured}/{count}] Saved: {filename}")
        
        cap.release()
        if preview:
            cv2.destroyAllWindows()
        
        print(f"\n{'='*60}")
        print(f"CAPTURE COMPLETE: {captured}/{count} images saved")
        print(f"Location: {student_dir}")
        print(f"{'='*60}\n")
        
        return captured > 0
    
    def _sanitize_id(self, student_id: str) -> str:
        """Sanitize student ID for filesystem."""
        import re
        # Keep only alphanumeric, underscore, hyphen
        sanitized = re.sub(r'[^a-zA-Z0-9_-]', '', student_id.strip())
        return sanitized.upper()
    
    def _sanitize_name(self, name: str) -> str:
        """Sanitize name for display."""
        return name.strip()[:50]
    
    def list_students(self):
        """List all captured students."""
        print(f"\n{'='*60}")
        print(f"CAPTURED STUDENTS in {self.output_dir}")
        print(f"{'='*60}")
        
        if not self.output_dir.exists():
            print("No training data directory found.")
            return
        
        student_dirs = [d for d in self.output_dir.iterdir() if d.is_dir()]
        
        if not student_dirs:
            print("No students captured yet.")
            return
        
        total_images = 0
        for student_dir in sorted(student_dirs):
            images = list(student_dir.glob("*.jpg"))
            count = len(images)
            total_images += count
            print(f"  {student_dir.name}: {count} images")
        
        print(f"\nTotal: {len(student_dirs)} students, {total_images} images")
    
    def remove_student(self, student_id: str):
        """Remove a student's captured data."""
        student_id = self._sanitize_id(student_id)
        student_dir = self.output_dir / student_id
        
        if student_dir.exists():
            import shutil
            shutil.rmtree(student_dir)
            print(f"Removed: {student_id}")
        else:
            print(f"Student not found: {student_id}")


def main():
    parser = argparse.ArgumentParser(
        description="Secure Webcam Face Capture for Student Registration",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python capture_faces.py                    # Interactive mode
  python capture_faces.py --id STU001 --name "John Doe" --count 50
  python capture_faces.py --camera 1         # Use camera index 1
  python capture_faces.py --list             # Show captured students
  python capture_faces.py --remove STU001    # Remove student data
  python capture_faces.py --train            # Train model after capture

Security Notes:
  - Runs completely offline (no web server)
  - Images stored locally in training_faces/
  - No network communication
  - Run on secure/air-gapped machine if needed
        """
    )
    
    parser.add_argument('--id', type=str, help='Student ID (e.g., STU001)')
    parser.add_argument('--name', type=str, help='Student full name')
    parser.add_argument('--count', '-c', type=int, default=50, 
                       help='Number of images to capture (default: 50)')
    parser.add_argument('--camera', type=int, default=0,
                       help='Camera index (default: 0)')
    parser.add_argument('--output', '-o', type=Path, default=Path("training_faces"),
                       help='Output directory (default: training_faces)')
    parser.add_argument('--list', '-l', action='store_true',
                       help='List captured students and exit')
    parser.add_argument('--remove', type=str, metavar='ID',
                       help='Remove student data and exit')
    parser.add_argument('--train', '-t', action='store_true',
                       help='Train model after capture')
    parser.add_argument('--no-preview', action='store_true',
                       help='Disable preview window (for headless)')
    
    args = parser.parse_args()
    
    # Initialize capture
    try:
        capture = FaceCapture(output_dir=args.output)
    except Exception as e:
        print(f"Error initializing: {e}")
        sys.exit(1)
    
    # Handle list/remove commands
    if args.list:
        capture.list_students()
        return
    
    if args.remove:
        capture.remove_student(args.remove)
        return
    
    # Interactive mode if no ID provided
    if not args.id:
        print("\n" + "="*60)
        print("SECURE WEBCAM FACE CAPTURE")
        print("="*60)
        print("This runs OFFLINE - no web server, no network.")
        print()
        
        args.id = input("Student ID (e.g., STU001): ").strip()
        if not args.id:
            print("Error: Student ID required")
            sys.exit(1)
        
        args.name = input("Student Name: ").strip()
        if not args.name:
            print("Error: Student name required")
            sys.exit(1)
        
        count_input = input(f"Number of images [{args.count}]: ").strip()
        if count_input:
            try:
                args.count = int(count_input)
            except ValueError:
                pass
        
        camera_input = input(f"Camera index [{args.camera}]: ").strip()
        if camera_input:
            try:
                args.camera = int(camera_input)
            except ValueError:
                pass
    
    # Validate
    if not args.name:
        print("Error: --name required when using --id")
        sys.exit(1)
    
    # Capture
    success = capture.capture_student(
        student_id=args.id,
        name=args.name,
        count=args.count,
        camera_index=args.camera,
        preview=not args.no_preview
    )
    
    if not success:
        sys.exit(1)
    
    # Train if requested
    if args.train:
        print("\nTraining model...")
        import subprocess
        result = subprocess.run([
            sys.executable, "train_faces.py", 
            "--data-dir", str(args.output)
        ])
        if result.returncode != 0:
            print("Training failed!")
            sys.exit(1)
    
    # Show summary
    capture.list_students()


if __name__ == '__main__':
    main()