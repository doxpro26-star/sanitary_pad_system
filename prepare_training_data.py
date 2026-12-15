#!/usr/bin/env python3
"""
Prepare Training Data Script
Helps organize reference photos into the correct folder structure for training.

Usage:
    python prepare_training_data.py --source ./raw_photos --output ./faces --pattern "{id}_{name}.jpg"
    
This script can:
1. Rename files to match student IDs
2. Organize into student folders
3. Validate photos have detectable faces
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

import cv2
from app.face_detection import FaceDetector


def validate_face(image_path: Path, detector: FaceDetector) -> bool:
    """Check if image contains a detectable face."""
    img = cv2.imread(str(image_path))
    if img is None:
        return False
    
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = detector.face_cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50)
    )
    return len(faces) > 0


def main():
    parser = argparse.ArgumentParser(
        description="Prepare and organize training photos for face recognition"
    )
    parser.add_argument(
        '--source', '-s',
        type=Path,
        required=True,
        help='Source directory with raw photos'
    )
    parser.add_argument(
        '--output', '-o',
        type=Path,
        required=True,
        help='Output directory for organized training data'
    )
    parser.add_argument(
        '--pattern', '-p',
        type=str,
        default="{id}_{name}.jpg",
        help='Filename pattern for source files (use {id} and {name} placeholders)'
    )
    parser.add_argument(
        '--validate', '-v',
        action='store_true',
        help='Validate each photo has a detectable face'
    )
    parser.add_argument(
        '--copy', '-c',
        action='store_true',
        help='Copy instead of move files'
    )
    
    args = parser.parse_args()
    
    if not args.source.exists():
        print(f"Error: Source directory not found: {args.source}")
        sys.exit(1)
    
    # Initialize face detector for validation
    detector = FaceDetector()
    
    # Create output directory
    args.output.mkdir(parents=True, exist_ok=True)
    
    # Find all image files
    extensions = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
    image_files = [f for f in args.source.iterdir() 
                   if f.is_file() and f.suffix.lower() in extensions]
    
    if not image_files:
        print("No image files found in source directory.")
        sys.exit(1)
    
    print(f"Found {len(image_files)} image(s) in {args.source}")
    print(f"Output directory: {args.output}")
    print(f"Pattern: {args.pattern}")
    print()
    
    # Parse pattern to extract ID and name
    # Simple approach: assume format like "STU001_John Doe.jpg"
    import re
    
    processed = 0
    skipped = 0
    
    for img_file in image_files:
        # Try to parse student ID and name from filename
        stem = img_file.stem
        
        # Try common patterns
        # Pattern 1: ID_Name
        # Pattern 2: ID-Name
        # Pattern 3: Just ID
        
        parts = re.split(r'[_\-\.]', stem, 1)
        
        if len(parts) >= 2:
            student_id = parts[0].strip()
            name = parts[1].strip().replace('_', ' ').replace('-', ' ')
        else:
            # No separator - use filename as ID
            student_id = stem
            name = stem.replace('_', ' ').replace('-', ' ').title()
        
        # Sanitize
        student_id = re.sub(r'[^a-zA-Z0-9_-]', '', student_id)
        
        if not student_id:
            print(f"  ✗ Could not parse ID from: {img_file.name}")
            skipped += 1
            continue
        
        # Create student folder
        student_dir = args.output / student_id
        student_dir.mkdir(exist_ok=True)
        
        # Determine output filename (preserve extension)
        ext = img_file.suffix.lower()
        if ext not in extensions:
            ext = '.jpg'
        
        # Count existing files for this student
        existing = list(student_dir.glob(f"*{ext}"))
        if existing:
            out_name = f"{student_id}_{len(existing) + 1}{ext}"
        else:
            out_name = f"{student_id}_1{ext}"
        
        dest = student_dir / out_name
        
        # Validate face if requested
        if args.validate:
            if not validate_face(img_file, detector):
                print(f"  ⚠ No face detected in: {img_file.name} (skipping)")
                skipped += 1
                continue
        
        # Copy or move
        try:
            if args.copy:
                shutil.copy2(img_file, dest)
                action = "Copied"
            else:
                shutil.move(str(img_file), str(dest))
                action = "Moved"
            
            print(f"  ✓ {action}: {img_file.name} → {student_id}/{out_name}")
            processed += 1
            
        except Exception as e:
            print(f"  ✗ Error processing {img_file.name}: {e}")
            skipped += 1
    
    print()
    print("=" * 50)
    print(f"Complete: {processed} processed, {skipped} skipped")
    print(f"Training data ready in: {args.output}")
    print()
    print("Next step: Run training")
    print(f"  python train_faces.py --data-dir {args.output}")


if __name__ == '__main__':
    main()