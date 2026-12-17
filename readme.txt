================================================================================
        SANITARY PAD DISPENSER SYSTEM (FACE RECOGNITION + ESP32 IOT)
================================================================================

1. PROJECT OVERVIEW
--------------------------------------------------------------------------------
The Sanitary Pad Dispenser System is a smart hygiene and access-control web
application integrated with an ESP32 Wi-Fi microcontroller and relay module.
Registered users verify their identity by uploading or capturing a photo on the
web interface. When a registered face is verified using OpenCV Haar Cascades
and LBPH (Local Binary Patterns Histograms), the cloud server queues a 10-second
trigger command. The Wi-Fi-connected ESP32 polls the server over HTTPS and
activates a relay for 10 seconds to dispense a sanitary pad.

Key Highlights:
- Mobile-first DeepPink (#FF1493) web UI with an initial splash loader.
- OpenCV Haar Cascade face detection with phone EXIF auto-rotation and
  overlapping-box deduplication.
- OpenCV LBPH face recognition with configurable confidence threshold.
- Privacy-first prediction: uploaded and processed photos on /upload are
  immediately deleted from disk after returning the base64 result.
- Hidden Admin Enrollment Studio (/secret-studio-9x4k) to collect multiple
  camera shots or photos and train new users into the LBPH model.
- ESP32 IoT integration via HTTPS polling (/api/dispenser/poll) to trigger a
  relay for 10 seconds when a verified user is detected.


2. SYSTEM ARCHITECTURE & WORKFLOW
--------------------------------------------------------------------------------
[User Phone / Browser]
   |
   | 1. Upload / Capture Photo (POST /upload)
   v
[Flask Web Server on Render]
   |-- Reads image with PIL ImageOps.exif_transpose (fixes phone rotation)
   |-- Resizes oversized images (max 1200px) to save RAM & prevent timeouts
   |-- Detects faces via Haar Cascade (haarcascade_frontalface_default.xml)
   |-- Deduplicates overlapping boxes & tiny background false positives
   |-- Recognizes face(s) via LBPHFaceRecognizer (face_recognizer.yml)
   |-- Encodes annotated result as base64 data URL & deletes temp files
   |-- If verified user found -> queues 10s trigger in _dispenser_state
   v
[ESP32 + Relay Module on Local Wi-Fi]
   |-- Polls GET /api/dispenser/poll every 1.5 seconds over HTTPS
   |-- Receives {"trigger": true, "duration_sec": 10, ...}
   |-- Turns Relay ON (GPIO 26) for 10 seconds, then turns Relay OFF


3. TECH STACK
--------------------------------------------------------------------------------
- Backend Framework : Python 3.11, Flask 3.x, Werkzeug, Gunicorn
- Computer Vision   : OpenCV (opencv-contrib-python), Haar Cascade, LBPH
- Image Processing  : Pillow (PIL ImageOps.exif_transpose), NumPy
- Frontend          : HTML5, CSS3 (DeepPink #FF1493 theme), Vanilla JS
- IoT Hardware      : ESP32 Dev Board, 5V Relay Module, Arduino IDE (HTTPClient)
- Deployment        : Render (render.yaml / Procfile)


4. PROJECT STRUCTURE
--------------------------------------------------------------------------------
- run.py                         : Application entry point (Flask dev/Gunicorn)
- requirements.txt               : Python dependencies
- render.yaml / Procfile         : Render deployment config
                                   (gunicorn -w 1 --threads 4 --timeout 120)
- app/__init__.py                : Flask app factory, config, JSON error handlers
- app/routes.py                  : Web routes, /upload, /api/*, /secret-studio-9x4k,
                                   /api/dispenser/poll, /api/dispenser/status
- app/face_detection.py          : FaceDetector (Haar Cascade + LBPH + EXIF + NMS)
- app/student_db.py              : Thread-safe JSON user database (students.json)
- app/templates/base.html        : Base HTML layout
- app/templates/index.html       : Main Dispenser Access & Face Verify UI
- app/templates/secret_enroll.html : Hidden Enrollment & Training Studio UI
- app/static/css/main.css        : DeepPink mobile-first styling & splash loader
- app/static/js/main.js          : Upload, preview, safe JSON parsing, results UI
- app/static/js/secret_enroll.js : Live camera auto-collect (10 shots) & trainer
- app/static/hero.png            : Health Ambassador illustration
- app/models/                    : Trained LBPH model (face_recognizer.yml),
                                   labels.pkl, student_info.pkl, students.json
- esp32_dispenser/esp32_dispenser.ino : Arduino sketch for ESP32 + 10s relay


5. API ENDPOINTS & ROUTES
--------------------------------------------------------------------------------
- GET  /                         : Main Sanitary Pad Dispenser verification page
- GET  /health                   : Health check endpoint (returns status: healthy)
- POST /upload                   : Accepts photo, runs detection/recognition,
                                   auto-deletes temp files, queues 10s trigger
                                   if verified user is detected
- GET  /secret-studio-9x4k       : Hidden admin page to collect faces & train
                                   (customizable via SECRET_ENROLL_SLUG env var)
- POST /api/secret/collect-train : Saves valid Haar-detected face samples and
                                   retrains the LBPH model
- GET  /api/students             : List all registered users
- POST /api/students             : Register a user with a single reference photo
- DELETE /api/students/<id>      : Delete a registered user
- POST /api/train                : Retrain LBPH model from registered users
- GET  /api/train/status         : Get model training status and user count
- GET  /api/dispenser/poll       : Polled by ESP32; returns & consumes pending
                                   10s trigger (optional ESP32_API_KEY check)
- GET  /api/dispenser/status     : Check if ESP32 is online and trigger pending


6. ENVIRONMENT VARIABLES (OPTIONAL)
--------------------------------------------------------------------------------
- PORT                    : Server port (default: 5000 locally, 10000 on Render)
- SECRET_KEY              : Flask session secret key
- SECRET_ENROLL_SLUG      : Secret URL path (default: secret-studio-9x4k)
- LBPH_CONFIDENCE_THRESHOLD : LBPH distance threshold (default: 65; lower = stricter)
- RELAY_DURATION_SEC      : Relay ON duration in seconds (default: 10)
- ESP32_API_KEY           : Optional API key required on /api/dispenser/poll


7. LOCAL SETUP & DEPLOYMENT
--------------------------------------------------------------------------------
Local Run:
  1. pip install -r requirements.txt
  2. python run.py
  3. Open http://localhost:5000 (Main UI)
     Open http://localhost:5000/secret-studio-9x4k (Enroll & Train Faces)

ESP32 Setup:
  1. Open esp32_dispenser/esp32_dispenser.ino in Arduino IDE.
  2. Set WIFI_SSID, WIFI_PASSWORD, SERVER_URL (your Render URL), and RELAY_PIN.
  3. Flash to ESP32. When a verified face is detected on the website, the relay
     turns ON for 10 seconds and then turns OFF.


================================================================================
                    APPROXIMATE VIVA QUESTIONS & ANSWERS
================================================================================

Q1. What is the main objective of your project?
A1. The objective is to build a smart, contactless, and hygienic Sanitary Pad
    Dispenser System that verifies registered users via facial recognition on a
    web interface and automatically triggers a physical dispenser mechanism
    (10-second relay) using a Wi-Fi-enabled ESP32 microcontroller.

Q2. Which algorithm do you use for face detection, and how does it work?
A2. We use OpenCV's Haar Cascade Classifier (haarcascade_frontalface_default.xml).
    It uses Haar-like edge/line/center features computed rapidly via an integral
    image and passes image regions through a cascade of boosted classifiers to
    quickly reject non-face regions and locate faces.

Q3. Which algorithm do you use for face recognition, and why?
A3. We use LBPH (Local Binary Patterns Histograms) from OpenCV
    (cv2.face.LBPHFaceRecognizer_create). LBPH compares each pixel with its
    3x3 neighbors to form binary texture patterns, builds spatial histograms,
    and measures histogram distance. It is lightweight, works well on CPU without
    a GPU, can be trained on small datasets, and handles moderate lighting
    variations—making it ideal for free-tier cloud servers like Render.

Q4. What does the LBPH confidence/distance score mean in your code?
A4. In OpenCV's LBPH, the predicted value is a distance metric where 0 means a
    perfect match and higher values mean less similarity. In our system, a
    face with distance < 65 (configurable via LBPH_CONFIDENCE_THRESHOLD) is
    marked as VERIFIED, while distance >= 65 is rejected as an Unregistered User.

Q5. Why do you apply histogram equalization (cv2.equalizeHist) and resize to
    200x200 before recognition?
A5. Resizing every face ROI to 200x200 ensures uniform spatial grid dimensions
    for LBPH histograms, and cv2.equalizeHist() normalizes brightness and
    contrast so lighting differences between enrollment and verification photos
    have less impact on recognition accuracy.

Q6. Why did phone photos sometimes fail to detect faces initially, and how did
    you solve it?
A6. Mobile cameras often store portrait photos rotated 90 or 270 degrees in
    raw pixel data with an EXIF Orientation tag. OpenCV's cv2.imread() ignores
    EXIF orientation, feeding a sideways face to the frontal Haar cascade. We
    solved this by loading images with Pillow's ImageOps.exif_transpose() to
    rotate them upright before face detection.

Q7. Why did multiple bounding boxes sometimes appear on a single-person photo,
    and how did you fix it?
A7. Haar cascades scan across multiple scales and can produce overlapping boxes
    around the same face or small false positives on background/clothing textures.
    We fixed this by scaling minSize proportionally to the image dimensions,
    increasing minNeighbors, and implementing _deduplicate_faces() using IoU
    (Intersection over Union > 0.3) and center-containment checks plus outlier
    filtering (< 35% of the largest face width).

Q8. How do you handle user privacy for uploaded verification photos?
A8. In POST /upload (app/routes.py), the uploaded photo and temporary processed
    image are read into memory, encoded as a base64 data URL for immediate
    display in the browser, and immediately deleted from the server's disk in
    a Python finally block so no verification photos remain stored on the server.

Q9. How does the cloud website communicate with the ESP32 on local Wi-Fi?
A9. Because the ESP32 is behind a local Wi-Fi router without a public IP, the
    cloud server cannot push directly to the ESP32. Instead, the ESP32 polls
    GET /api/dispenser/poll over HTTPS every 1.5 seconds. When a verified user
    is detected on /upload, the server sets a thread-safe pending trigger flag.
    The ESP32 receives {"trigger": true, "duration_sec": 10}, turns the relay
    ON for 10 seconds, and the server atomically clears the flag so it triggers
    only once.

Q10. Why do you use a relay module with the ESP32 instead of driving the
     dispenser motor directly from GPIO?
A10. ESP32 GPIO pins output 3.3V at low current (typically ~20-40 mA max),
     which cannot safely drive motors, solenoids, or higher-voltage loads. A
     relay module acts as an electrically isolated switch controlled by the
     3.3V GPIO signal to safely switch the dispenser's power load.

Q11. Why did you configure Gunicorn with 1 worker and 4 threads on Render?
A11. Render's free tier has a 512 MB RAM limit. Running 4 separate Gunicorn
     worker processes loads 4 copies of OpenCV, NumPy, and the trained model,
     which can exceed 512 MB and cause HTTP 502 Out-Of-Memory crashes. Using
     `-w 1 --threads 4 --timeout 120` keeps memory usage within a single process
     while still handling concurrent requests and preventing worker timeouts.

Q12. What is the purpose of the secret URL (/secret-studio-9x4k)?
A12. It separates public verification from administrative enrollment. Only
     authorized administrators who know the secret path can access the camera
     collector and multi-photo trainer to enroll new users, collect 10 face
     samples at once, retrain the LBPH model, or remove users.

Q13. What happens if an unregistered/unknown person tries to use the system?
A13. Haar cascade detects the face, LBPH compares it against trained users, and
     because the distance is >= 65, the system marks the person as "Unregistered
     User" (UNVERIFIED) and does NOT queue the ESP32 relay trigger.

Q14. What are the limitations of the current system and possible future
     enhancements?
A14. Limitations:
     - Render's free tier uses an ephemeral filesystem, so runtime-enrolled
       students reset on container sleep/redeploy unless stored in a persistent
       database or committed to the repo.
     - Haar Cascade + LBPH are sensitive to extreme side profiles or heavy
       occlusions compared to deep learning models (like FaceNet/ArcFace).
     Future Enhancements:
     - Store user embeddings and dispense logs in PostgreSQL / cloud storage.
     - Add liveness/anti-spoofing detection (e.g., blink detection) to prevent
       photo-of-a-photo spoofing.
     - Add pad stock-level sensor monitoring (IR/ultrasonic) reported by ESP32.
================================================================================
