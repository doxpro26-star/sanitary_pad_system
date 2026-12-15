"""
Student Database Module.
Simple JSON-based database for storing student information.
In production, replace with a proper database (SQLite, PostgreSQL, etc.).
"""
import json
import os
from typing import List, Dict, Optional
from threading import Lock
from dataclasses import dataclass, asdict

@dataclass
class Student:
    """Student data model."""
    id: str
    name: str
    photo_path: str
    created_at: str
    updated_at: str

class StudentDatabase:
    """
    Thread-safe student database using JSON file storage.
    """
    
    def __init__(self, db_path: str = None):
        """
        Initialize the student database.
        
        Args:
            db_path: Path to JSON database file
        """
        if db_path is None:
            db_path = os.path.join(
                os.path.dirname(__file__), 'models', 'students.json'
            )
        
        self.db_path = db_path
        self._lock = Lock()
        self._ensure_db_exists()
    
    def _ensure_db_exists(self):
        """Create database file if it doesn't exist."""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        if not os.path.exists(self.db_path):
            with open(self.db_path, 'w') as f:
                json.dump({}, f)
    
    def _load(self) -> Dict:
        """Load database from file."""
        with self._lock:
            with open(self.db_path, 'r') as f:
                return json.load(f)
    
    def _save(self, data: Dict):
        """Save database to file."""
        with self._lock:
            with open(self.db_path, 'w') as f:
                json.dump(data, f, indent=2)
    
    def get_all_students(self) -> List[Dict]:
        """Get all students as list of dictionaries."""
        data = self._load()
        return [
            {
                'id': student_id,
                'name': info['name'],
                'photo_path': info['photo_path'],
                'photo_url': info.get('photo_url', ''),
                'created_at': info.get('created_at', ''),
                'updated_at': info.get('updated_at', '')
            }
            for student_id, info in data.items()
        ]
    
    def get_student(self, student_id: str) -> Optional[Dict]:
        """Get a single student by ID."""
        data = self._load()
        if student_id in data:
            info = data[student_id]
            return {
                'id': student_id,
                'name': info['name'],
                'photo_path': info['photo_path'],
                'photo_url': info.get('photo_url', ''),
                'created_at': info.get('created_at', ''),
                'updated_at': info.get('updated_at', '')
            }
        return None
    
    def add_student(self, student_id: str, name: str, photo_path: str) -> Student:
        """
        Add a new student or update existing one.
        
        Args:
            student_id: Unique student identifier
            name: Student's full name
            photo_path: Path to reference photo
            
        Returns:
            Created/updated Student object
        """
        from datetime import datetime
        
        now = datetime.utcnow().isoformat()
        photo_url = f"/static/uploads/references/{os.path.basename(photo_path)}"
        
        data = self._load()
        
        if student_id in data:
            created_at = data[student_id].get('created_at', now)
        else:
            created_at = now
        
        student_data = {
            'name': name,
            'photo_path': photo_path,
            'photo_url': photo_url,
            'created_at': created_at,
            'updated_at': now
        }
        
        data[student_id] = student_data
        self._save(data)
        
        return Student(
            id=student_id,
            name=name,
            photo_path=photo_path,
            created_at=created_at,
            updated_at=now
        )
    
    def delete_student(self, student_id: str) -> bool:
        """
        Delete a student from the database.
        
        Args:
            student_id: ID of student to delete
            
        Returns:
            True if deleted, False if not found
        """
        data = self._load()
        if student_id in data:
            # Optionally delete the photo file
            photo_path = data[student_id].get('photo_path')
            if photo_path and os.path.exists(photo_path):
                try:
                    os.remove(photo_path)
                except OSError:
                    pass  # Ignore file deletion errors
            
            del data[student_id]
            self._save(data)
            return True
        return False
    
    def update_student(self, student_id: str, name: str = None, photo_path: str = None) -> Optional[Student]:
        """
        Update student information.
        
        Args:
            student_id: ID of student to update
            name: New name (optional)
            photo_path: New photo path (optional)
            
        Returns:
            Updated Student object or None if not found
        """
        from datetime import datetime
        
        data = self._load()
        if student_id not in data:
            return None
        
        now = datetime.utcnow().isoformat()
        
        if name is not None:
            data[student_id]['name'] = name
        
        if photo_path is not None:
            data[student_id]['photo_path'] = photo_path
            data[student_id]['photo_url'] = f"/static/uploads/references/{os.path.basename(photo_path)}"
        
        data[student_id]['updated_at'] = now
        self._save(data)
        
        info = data[student_id]
        return Student(
            id=student_id,
            name=info['name'],
            photo_path=info['photo_path'],
            created_at=info['created_at'],
            updated_at=now
        )
    
    def get_count(self) -> int:
        """Get total number of students."""
        return len(self._load())
    
    def search_students(self, query: str) -> List[Dict]:
        """
        Search students by name or ID.
        
        Args:
            query: Search query string
            
        Returns:
            List of matching students
        """
        query = query.lower()
        students = self.get_all_students()
        return [
            s for s in students
            if query in s['name'].lower() or query in s['id'].lower()
        ]