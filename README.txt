CyberSentinel - Real-Time Phishing & Deepfake Audio Detector

Overview
--------
CyberSentinel is a full-stack cybersecurity application that analyzes suspicious audio and text to identify possible phishing threats and deepfake-style audio risks. The system provides a React dashboard, FastAPI backend, SQLite storage, risk scoring, alerts, and scan reports.

Current Detection Approach
--------------------------
1. Audio Analysis
   - User uploads a .wav or .mp3 audio file.
   - The backend temporarily stores the file.
   - SpeechRecognition converts spoken audio into text.
   - The transcript is passed to the phishing text detector.
   - The generated phishing score is used as the current audio threat confidence in the upload flow.

2. Phishing Text Detection
   - Text is analyzed using an NLP pipeline.
   - TF-IDF converts words and two-word phrases into numerical features.
   - Logistic Regression predicts whether the text is Safe or Phishing.
   - If the ML model is unavailable, the system falls back to keyword-based rules using terms such as urgent, OTP, bank, verify, account, click, locked, suspended, and credentials.

3. Deepfake Audio Model
   - The project includes a Random Forest audio classifier.
   - It extracts audio features such as MFCC, Mel Spectrogram, Spectral Contrast, and Chroma.
   - It predicts Real or Deepfake audio based on trained features.
   - Note: the uploaded-audio flow currently uses transcript-based phishing detection as the primary detector. The Random Forest deepfake function exists in the backend and can be integrated into the final audio analysis flow.

Risk Scoring
------------
The final risk score is calculated using:

    risk_score = (deepfake_score * 0.6) + (phishing_score * 0.4)

Risk levels:
* 0 - 30: Low
* 31 - 70: Medium
* 71 - 100: High

Software Tools
--------------
* Frontend: HTML, Tailwind CSS, JavaScript
* Backend: Python, FastAPI
* Database: SQLite with SQLAlchemy
* Machine Learning: Scikit-learn, TF-IDF, Logistic Regression, Random Forest
* Audio Processing: Librosa, SoundFile, SpeechRecognition, Pydub
* Data Handling: NumPy, CSV, Joblib
* Charts and UI: Recharts, Lucide Icons
* IDE: Visual Studio Code

System Features
---------------
* Real-time audio and text threat analysis
* Speech-to-text conversion for uploaded audio
* NLP-based phishing message detection
* Audio feature extraction for deepfake analysis
* Risk score generation and threat classification
* Interactive dashboard for monitoring scans
* Alerts and notifications for high-risk threats
* Scan history and report management
* Responsive user interface

Tech Stack
----------
* Frontend: HTML, Tailwind CSS, Recharts, Lucide Icons
* Backend: FastAPI, Python, SQLite, SQLAlchemy
* ML/NLP: Scikit-learn, TF-IDF, Logistic Regression, Random Forest
* Audio: Librosa, SpeechRecognition, Pydub, SoundFile

Project Structure
-----------------
* backend/
  * main.py: FastAPI application entry point.
  * database.py: SQLite database connection and setup.
  * models.py: SQLAlchemy database models for users, reports, and alerts.
  * schemas.py: Pydantic request and response schemas.
  * audio_pipeline.py: Audio transcription, phishing detection, audio feature extraction, model training, and risk scoring.
  * routers/: API routes for authentication, audio analysis, phishing detection, risk calculation, alerts, and reports.
  * models/: Saved ML models such as phishing_text_detector.joblib and deepfake_detector.joblib.
* frontend/
  * src/pages/: Dashboard and application pages.
  * src/components/: Reusable UI components.
  * src/services/api.js: Axios API configuration.
  * src/index.css: Tailwind and global styling.
* dataset/
  * real/: Real audio samples.
  * fake/: Fake/synthetic audio samples.
  * metadata.csv: Audio dataset labels.
  * text_metadata.csv: Text dataset labels.

How to Run Locally
------------------
Prerequisites:
* Python 3.x
* Node.js and npm
* ffmpeg is recommended for reliable MP3 conversion through Pydub

1. Start the Backend Server
   - Open a terminal and navigate to the backend folder:

        cd backend

   - Install required dependencies:

        python -m pip install -r requirements.txt

   - Start the FastAPI server:

        python -m uvicorn main:app --port 8000

   - Backend API:

        http://127.0.0.1:8000

   - Swagger API documentation:

        http://127.0.0.1:8000/docs

2. Start the Frontend Server
   - Open another terminal and navigate to the frontend folder:

        cd frontend

   - Install dependencies:

        npm install

   - Start the Vite development server:

        npm run dev

   - Frontend URL:

        http://localhost:5173

Important API Endpoints
-----------------------
* POST /analyze-audio/ - Upload and analyze audio.
* POST /analyze-text/ - Analyze text for phishing.
* POST /calculate-risk/ - Calculate final risk score.
* GET /alerts/ - View alerts.
* GET /reports/ - View scan reports.
* POST /auth/signup - Create a user account.
* POST /auth/login - Login and receive an access token.

Timestamp Handling
------------------
* Backend reports and alerts are stored using UTC time.
* The frontend can display alert timestamps in Asia/Kolkata time, which is Indian Standard Time (UTC + 5:30).

Conclusion
----------
CyberSentinel combines machine learning, NLP, audio processing, risk scoring, and dashboard monitoring to support detection of phishing and suspicious audio-based threats. It improves user awareness by showing clear threat labels, confidence scores, alerts, and historical scan reports.
