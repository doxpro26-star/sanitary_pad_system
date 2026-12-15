# Student Face Detection System

A professional, mobile-responsive Flask web application for student identification using Haar cascade face detection and LBPH (Local Binary Patterns Histograms) face recognition.

## Features

- **Mobile-First Responsive UI** - Works beautifully on all devices (320px to 1440px+)
- **Haar Cascade Face Detection** - OpenCV's proven face detection algorithm
- **LBPH Face Recognition** - Local Binary Patterns for student identification
- **Drag & Drop Photo Upload** - Intuitive file upload with preview
- **Student Management** - Add, view, and delete registered students
- **Real-time Results** - Visual feedback with confidence scores
- **Accessibility (WCAG 2.1 AA)** - Keyboard navigation, screen reader support, semantic HTML
- **Professional Design System** - Consistent spacing, typography, colors, and components
- **Security Best Practices** - File validation, size limits, CSP-ready, secure headers

## Screenshots

### Desktop View
![Desktop](docs/screenshots/desktop.png)

### Mobile View
![Mobile](docs/screenshots/mobile.png)

## Quick Start

### Prerequisites

- Python 3.9+
- pip (Python package manager)

### Installation

1. **Clone/Navigate to the project:**
   ```bash
   cd student_face_detection
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv venv
   
   # Windows
   venv\Scripts\activate
   
   # macOS/Linux
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment (optional):**
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

5. **Run the application:**
   ```bash
   python run.py
   ```

6. **Open in browser:**
   Navigate to `http://localhost:5000`

## Usage

### Detecting Students

1. **Upload a photo** - Click or drag & drop an image (PNG, JPG, GIF, WebP up to 16MB)
2. **Click "Detect Students"** - The system will process the image
3. **View results** - See detected faces with recognition results and confidence scores
4. **Download** - Save the annotated result image

### Managing Students

1. **Click "Add Student"** - Opens the registration modal
2. **Enter Student ID** - Unique identifier (e.g., STU001)
3. **Enter Full Name** - Student's name
4. **Upload Reference Photo** - Clear, front-facing photo works best
5. **Submit** - Student is added and model is retrained automatically

### Tips for Best Recognition

- Use well-lit, front-facing photos for reference images
- Avoid sunglasses, masks, or heavy shadows
- Higher resolution photos improve accuracy
- The system works best with 1-5 faces per detection image

## Project Structure

```
student_face_detection/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── routes.py            # HTTP routes & API endpoints
│   ├── face_detection.py    # Haar cascade + LBPH recognition
│   ├── student_db.py        # JSON-based student database
│   ├── templates/
│   │   ├── base.html        # Base template with layout
│   │   ├── index.html       # Main page
│   │   └── errors/          # Error pages (404, 500, 413)
│   ├── static/
│   │   ├── css/
│   │   │   └── main.css     # Complete design system
│   │   ├── js/
│   │   │   └── main.js      # Frontend application logic
│   │   ├── images/          # Static images
│   │   └── uploads/         # User uploads (auto-created)
│   └── models/              # Trained models & database
├── run.py                   # Entry point
├── requirements.txt         # Python dependencies
├── .env.example            # Environment template
└── README.md               # This file
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Main page with upload form |
| POST | `/upload` | Upload photo for face detection |
| GET | `/api/students` | List all registered students |
| POST | `/api/students` | Add new student (multipart/form-data) |
| DELETE | `/api/students/<id>` | Delete a student |

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | dev-key | Flask secret key (CHANGE IN PRODUCTION) |
| `PORT` | 5000 | Server port |
| `FLASK_DEBUG` | true | Debug mode |
| `MAX_CONTENT_LENGTH` | 16777216 | Max upload size (16MB) |

### Face Recognition Tuning

Edit `app/face_detection.py` to adjust:
- `confidence_threshold` (line ~130): Lower = stricter matching (default: 75)
- `minSize` in `detectMultiScale`: Minimum face size to detect
- LBPH parameters in `cv2.face.LBPHFaceRecognizer_create()`

## Production Deployment

### Using Gunicorn (Recommended)

```bash
# Install gunicorn
pip install gunicorn

# Run with 4 workers
gunicorn -w 4 -b 0.0.0.0:5000 run:app

# With custom config
gunicorn -c gunicorn.conf.py run:app
```

### Docker Deployment

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
EXPOSE 5000

CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "run:app"]
```

```bash
docker build -t student-face-detection .
docker run -p 5000:5000 student-face-detection
```

### Security Checklist for Production

- [ ] Change `SECRET_KEY` to a strong random value
- [ ] Set `FLASK_DEBUG=false`
- [ ] Enable HTTPS (use reverse proxy like Nginx + Certbot)
- [ ] Configure CSP headers
- [ ] Set secure cookie flags
- [ ] Use a proper database (PostgreSQL/MySQL)
- [ ] Set up logging and monitoring
- [ ] Configure file upload restrictions
- [ ] Run security audit: `pip install safety && safety check`

## Technology Stack

- **Backend**: Flask 3.x, OpenCV 4.x, NumPy
- **Frontend**: Vanilla ES6+, CSS Custom Properties, Semantic HTML5
- **Face Detection**: OpenCV Haar Cascades
- **Face Recognition**: OpenCV LBPH (Local Binary Patterns Histograms)
- **Storage**: JSON file-based (easily migratable to SQL)

## Browser Support

- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+
- Mobile browsers (iOS Safari, Chrome for Android)

## Accessibility Features

- Semantic HTML5 structure
- ARIA labels and roles
- Keyboard navigation support
- Focus management
- Screen reader compatible
- Sufficient color contrast (4.5:1 minimum)
- Reduced motion support
- Skip links

## Performance

- Mobile-first responsive CSS
- Deferred JavaScript loading
- Optimized image handling
- Efficient event delegation
- Minimal dependencies

## License

MIT License - Feel free to use for educational and commercial purposes.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `pytest`
5. Submit a pull request

## Troubleshooting

### "No trained model available"
Add at least one student with a reference photo before attempting detection.

### Poor recognition accuracy
- Ensure reference photos are clear, well-lit, front-facing
- Adjust `confidence_threshold` in `face_detection.py`
- Add multiple reference photos per student (future enhancement)

### Camera not working on mobile
- Ensure HTTPS (required for camera access)
- Check browser permissions
- Use `capture="environment"` for rear camera

### Large file upload fails
- Increase `MAX_CONTENT_LENGTH` in config
- Check Nginx/Apache `client_max_body_size` if using reverse proxy

## Support

For issues and feature requests, please open a GitHub issue.

---

**Built with Flask, OpenCV, and modern web standards** 🎓📸