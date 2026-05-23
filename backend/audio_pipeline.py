import csv
import os
import random
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Dict, Optional, Tuple

import librosa
import numpy as np
import soundfile as sf
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

try:
    import speech_recognition as sr
except ImportError:
    sr = None

try:
    from pydub import AudioSegment
except ImportError:
    AudioSegment = None

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = PROJECT_ROOT / 'dataset'
MODEL_DIR = PROJECT_ROOT / 'backend' / 'models'
MODEL_PATH = MODEL_DIR / 'deepfake_detector.joblib'
TEXT_MODEL_PATH = MODEL_DIR / 'phishing_text_detector.joblib'
TMP_DIR = PROJECT_ROOT / 'backend' / 'tmp'

CLASS_LABELS = ['Real', 'Deepfake']

_cached_model = None
_cached_text_model = None


def ensure_directories() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    (DATASET_DIR / 'real').mkdir(parents=True, exist_ok=True)
    (DATASET_DIR / 'fake').mkdir(parents=True, exist_ok=True)


def convert_mp3_to_wav(source_path: Path, target_path: Path) -> None:
    if AudioSegment is None:
        raise RuntimeError('MP3 conversion requires pydub. Install it with pip install pydub.')
    try:
        with open(str(source_path), 'rb') as source_file:
            audio = AudioSegment.from_file(source_file, format=source_path.suffix.lower().replace('.', ''))
            audio.export(str(target_path), format='wav')
    except Exception as exc:
        raise RuntimeError(
            'MP3 conversion failed. Ensure ffmpeg or avconv is installed and available on your PATH.'
        ) from exc


def normalize_and_trim(y: np.ndarray) -> np.ndarray:
    if y.size == 0:
        return y
    y = librosa.util.normalize(y)
    y, _ = librosa.effects.trim(y, top_db=20)
    return y


def load_audio_file(file_path: Path, sr: int = 22050) -> Tuple[np.ndarray, int]:
    if file_path.suffix.lower() == '.mp3':
        temp_wav = TMP_DIR / f'{file_path.stem}.wav'
        convert_mp3_to_wav(file_path, temp_wav)
        y, sr = librosa.load(str(temp_wav), sr=sr, mono=True)
        temp_wav.unlink(missing_ok=True)
    else:
        y, sr = librosa.load(str(file_path), sr=sr, mono=True)
    y = normalize_and_trim(y)
    return y, sr


def extract_mel_spectrogram(file_path: Path, n_mels: int = 128, target_width: int = 128) -> np.ndarray:
    y, sr = load_audio_file(file_path)
    if y.size == 0:
        raise ValueError(f'Audio file {file_path} contains no audio data.')
    mel = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=n_mels, fmax=8000)
    db = librosa.power_to_db(mel, ref=np.max)
    normalized = (db - db.min()) / (db.max() - db.min() + 1e-9)
    if normalized.shape[1] < target_width:
        pad_width = target_width - normalized.shape[1]
        normalized = np.pad(normalized, ((0, 0), (0, pad_width)), mode='constant')
    else:
        normalized = normalized[:, :target_width]
    return normalized.reshape((n_mels, target_width, 1))


def _safe_speech_engine() -> Optional[object]:
    if pyttsx3 is None:
        return None
    try:
        engine = pyttsx3.init()
        return engine
    except Exception:
        return None


def _save_voice_sample(text: str, output_path: Path, voice_id: Optional[str] = None, rate: Optional[int] = None) -> None:
    engine = _safe_speech_engine()
    if engine is None:
        raise RuntimeError('pyttsx3 is required for synthetic dataset generation.')
    if voice_id is not None:
        engine.setProperty('voice', voice_id)
    if rate is not None:
        engine.setProperty('rate', rate)
    engine.save_to_file(text, str(output_path))
    engine.runAndWait()


def generate_synthetic_dataset(num_real: int = 20, num_fake: int = 20) -> None:
    ensure_directories()
    real_dir = DATASET_DIR / 'real'
    fake_dir = DATASET_DIR / 'fake'

    if any(real_dir.iterdir()) and any(fake_dir.iterdir()):
        return

    real_phrases = [
        'Hello, this is a sample voice message verified by our service.',
        'The quick brown fox jumps over the lazy dog.',
        'Please confirm the transaction details before proceeding.',
        'I am calling to remind you about the security update.',
        'Your appointment has been scheduled for tomorrow afternoon.'
    ]

    fake_phrases = [
        'Urgent action required: confirm your bank account now.',
        'Your OTP code is 482951. Enter it immediately to avoid account suspension.',
        'Click the link and update your payment details today.',
        'This is a security alert. Failure to comply will close your account.',
        'Verify your login right away or your access will be revoked.'
    ]

    if _safe_speech_engine() is not None:
        engine = _safe_speech_engine()
        voices = engine.getProperty('voices')
        real_voice = voices[0].id if voices else None
        fake_voice = voices[1].id if len(voices) > 1 else real_voice
        for index in range(num_real):
            phrase = random.choice(real_phrases)
            output_path = real_dir / f'real_{index + 1:03d}.wav'
            _save_voice_sample(phrase, output_path, voice_id=real_voice, rate=150)
        for index in range(num_fake):
            phrase = random.choice(fake_phrases)
            output_path = fake_dir / f'fake_{index + 1:03d}.wav'
            _save_voice_sample(phrase, output_path, voice_id=fake_voice, rate=180)
    else:
        for index in range(num_real):
            output_path = real_dir / f'real_{index + 1:03d}.wav'
            _write_synthetic_wave(output_path, real=True, index=index)
        for index in range(num_fake):
            output_path = fake_dir / f'fake_{index + 1:03d}.wav'
            _write_synthetic_wave(output_path, real=False, index=index)

    write_metadata_csv()


def write_metadata_csv() -> None:
    metadata_path = DATASET_DIR / 'metadata.csv'
    rows = []
    for label in ['real', 'fake']:
        folder = DATASET_DIR / label
        for file_path in sorted(folder.glob('*.wav')):
            rows.append({'filename': file_path.name, 'label': label})
    with open(metadata_path, mode='w', newline='', encoding='utf-8') as metadata_file:
        writer = csv.DictWriter(metadata_file, fieldnames=['filename', 'label'])
        writer.writeheader()
        writer.writerows(rows)


def generate_text_dataset(num_safe: int = 200, num_phishing: int = 200) -> None:
    ensure_directories()
    text_meta = DATASET_DIR / 'text_metadata.csv'
    if text_meta.exists():
        return

    safe_phrases = [
        'Reminder: Your subscription renewal is scheduled for next week.',
        'This is a confirmation of your appointment for next Tuesday.',
        'Please review the attached report and let us know your feedback.',
        'Your order has shipped and will arrive within 3-5 business days.',
        'Thank you for contacting customer support. We will respond shortly.'
    ]

    phishing_phrases = [
        'Urgent: Confirm your bank account information to avoid suspension.',
        'Your OTP code is 482951. Enter it immediately to verify your identity.',
        'Click the link to update your payment details or your account will be closed.',
        'We detected suspicious activity. Provide your credentials to restore access.',
        'Immediate action required: transfer funds to prevent account freeze.'
    ]

    rows = []
    for i in range(num_safe):
        rows.append({'text': random.choice(safe_phrases), 'label': 'safe'})
    for i in range(num_phishing):
        rows.append({'text': random.choice(phishing_phrases), 'label': 'phishing'})

    # shuffle and write
    random.shuffle(rows)
    with open(text_meta, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['text', 'label'])
        writer.writeheader()
        writer.writerows(rows)


def load_text_dataset() -> Tuple[list, list]:
    ensure_directories()
    text_meta = DATASET_DIR / 'text_metadata.csv'
    if not text_meta.exists():
        generate_text_dataset()
    X = []
    y = []
    with open(text_meta, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            X.append(row['text'])
            y.append(0 if row['label'] == 'safe' else 1)
    return X, y


def build_text_pipeline() -> Pipeline:
    return Pipeline([
        ('tfidf', TfidfVectorizer(ngram_range=(1,2), max_features=5000)),
        ('clf', LogisticRegression(max_iter=1000))
    ])


def train_text_model() -> Pipeline:
    X, y = load_text_dataset()
    if not X:
        raise RuntimeError('No text dataset available for training.')
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    pipeline = build_text_pipeline()
    pipeline.fit(X_train, y_train)
    joblib.dump(pipeline, str(TEXT_MODEL_PATH))
    return pipeline


def load_trained_text_model() -> Pipeline:
    global _cached_text_model
    ensure_directories()
    if _cached_text_model is not None:
        return _cached_text_model
    if TEXT_MODEL_PATH.exists():
        _cached_text_model = joblib.load(str(TEXT_MODEL_PATH))
        return _cached_text_model
    _cached_text_model = train_text_model()
    return _cached_text_model


def predict_phishing_text_ml(text: str) -> Dict[str, object]:
    try:
        model = load_trained_text_model()
        proba = model.predict_proba([text])[0]
        phishing_confidence = float(proba[1] * 100.0)
        label = 'Phishing' if phishing_confidence >= 50.0 else 'Safe'
        return {
            'label': label,
            'risk_score': round(phishing_confidence, 2),
            'matches': [],
            'transcript': text.strip()
        }
    except Exception:
        return {
            'label': 'Safe',
            'risk_score': 0.0,
            'matches': [],
            'transcript': text.strip()
        }


def load_dataset() -> Tuple[np.ndarray, np.ndarray]:
    ensure_directories()
    if not (DATASET_DIR / 'metadata.csv').exists():
        generate_synthetic_dataset()

    X = []
    y = []
    metadata_path = DATASET_DIR / 'metadata.csv'
    with open(metadata_path, mode='r', encoding='utf-8') as metadata_file:
        reader = csv.DictReader(metadata_file)
        for row in reader:
            file_path = DATASET_DIR / row['label'] / row['filename']
            if not file_path.exists():
                continue
            features = extract_audio_features(file_path)
            X.append(features)
            y.append(0 if row['label'] == 'real' else 1)
    if not X:
        raise RuntimeError('No dataset files were found. Populate dataset/real and dataset/fake or generate synthetic audio first.')
    return np.array(X, dtype=np.float32), np.array(y, dtype=np.int32)


def extract_audio_features(file_path: Path) -> np.ndarray:
    y, sr = load_audio_file(file_path)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
    mel = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=64, fmax=8000)
    contrast = librosa.feature.spectral_contrast(y=y, sr=sr)
    chroma = librosa.feature.chroma_stft(y=y, sr=sr)
    features = np.concatenate([
        mfcc.mean(axis=1), mfcc.std(axis=1),
        mel.mean(axis=1), mel.std(axis=1),
        contrast.mean(axis=1), contrast.std(axis=1),
        chroma.mean(axis=1), chroma.std(axis=1)
    ])
    return features


def _write_synthetic_wave(output_path: Path, real: bool, index: int) -> None:
    sr = 22050
    duration = 3.0
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    if real:
        freqs = [220 + (index % 3) * 60, 330, 440]
        signal = sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)
        envelope = 0.6 * (1.0 + np.sin(2 * np.pi * 1.2 * t))
        signal = signal * envelope
    else:
        freqs = [440, 660, 880]
        signal = sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)
        noise = np.random.normal(0, 0.08, signal.shape)
        signal = signal * 0.5 + noise
        signal = signal * (0.8 + 0.2 * np.sin(2 * np.pi * 0.7 * t))
    signal = librosa.util.normalize(signal)
    sf.write(str(output_path), signal.astype(np.float32), sr)


def build_classifier() -> RandomForestClassifier:
    return RandomForestClassifier(n_estimators=100, random_state=42)


def train_model() -> RandomForestClassifier:
    X, y = load_dataset()
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    model = build_classifier()
    model.fit(X_train, y_train)
    joblib.dump(model, str(MODEL_PATH))
    return model


def load_trained_model() -> RandomForestClassifier:
    global _cached_model
    ensure_directories()
    if _cached_model is not None:
        return _cached_model
    if MODEL_PATH.exists():
        _cached_model = joblib.load(str(MODEL_PATH))
        return _cached_model
    _cached_model = train_model()
    return _cached_model


def predict_deepfake_score(file_path: Path) -> Tuple[str, float]:
    model = load_trained_model()
    features = extract_audio_features(file_path)
    probabilities = model.predict_proba(features.reshape(1, -1))[0]
    fake_confidence = float(probabilities[1] * 100.0)
    label = 'Deepfake' if fake_confidence >= 50.0 else 'Real'
    return label, round(fake_confidence, 2)


def transcribe_audio(file_path: Path) -> str:
    if sr is None:
        return ''
    wav_path = file_path
    if file_path.suffix.lower() == '.mp3':
        wav_path = TMP_DIR / f'{file_path.stem}.wav'
        convert_mp3_to_wav(file_path, wav_path)

    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(str(wav_path)) as source:
            audio = recognizer.record(source)
            text = recognizer.recognize_google(audio)
            return text
    except Exception:
        return ''
    finally:
        if wav_path != file_path and wav_path.exists():
            wav_path.unlink(missing_ok=True)


def analyze_phishing_text(text: str) -> Dict[str, object]:
    # Prefer ML-based detector if available, otherwise fall back to heuristic
    try:
        # If text model exists, use it
        if TEXT_MODEL_PATH.exists():
            return predict_phishing_text_ml(text)
    except Exception:
        pass

    # Fallback heuristic with enhanced keywords
    normalized = text.lower()
    categories = {
        'urgency': ['urgent', 'immediately', 'as soon as possible', 'right away', 'now', 'within minutes', 'within hours', 'within days', 'asap'],
        'banking': ['bank', 'account', 'payment', 'credit card', 'transaction', 'invoice', 'blocked', 'locked', 'suspended', 'verify', 'upi', 'pin', 'credentials', 'details'],
        'otp': ['otp', 'one-time password', 'verification code', 'security code', 'confirm code', 'enter code'],
        'threat': ['suspend', 'closed', 'revoked', 'compromise', 'risk', 'fraud', 'scam', 'illegal', 'block', 'lock'],
        'action': ['click', 'link', 'visit', 'enter', 'confirm', 'update', 'download', 'install']
    }
    weights = {
        'urgency': 20,
        'banking': 25,
        'otp': 30,
        'threat': 30,
        'action': 25
    }
    score = 0
    detected = []
    for category, phrases in categories.items():
        for phrase in phrases:
            if phrase in normalized:
                score += weights[category]
                detected.append(phrase)
    score = min(100.0, float(score))
    label = 'Phishing' if score >= 40 else 'Safe'
    return {
        'label': label,
        'risk_score': round(score, 2),
        'matches': detected,
        'transcript': text.strip()
    }


def calculate_final_risk(deepfake_score: float, phishing_score: float) -> Dict[str, object]:
    risk_score = round((deepfake_score * 0.6) + (phishing_score * 0.4), 2)
    if risk_score <= 30:
        classification = 'Low'
    elif risk_score <= 70:
        classification = 'Medium'
    else:
        classification = 'High'
    return {
        'risk_score': risk_score,
        'risk_classification': classification
    }


def analyze_uploaded_audio(upload_file) -> Dict[str, object]:
    ensure_directories()
    temp_file = TMP_DIR / f"{uuid.uuid4()}{Path(upload_file.filename).suffix.lower()}"
    with open(temp_file, 'wb') as buffer:
        shutil.copyfileobj(upload_file.file, buffer)
    try:
        upload_file.file.close()
        # Convert audio to text first, then use text ML model to classify
        transcript = transcribe_audio(temp_file)
        phishing = analyze_phishing_text(transcript)

        # Use text-based prediction as the primary detector for audio inputs
        deepfake_label = phishing['label']
        deepfake_confidence = phishing['risk_score']

        final_risk = calculate_final_risk(deepfake_confidence, phishing['risk_score'])
        return {
            'result': deepfake_label,
            'confidence': deepfake_confidence,
            'transcript': phishing['transcript'],
            'phishing_score': phishing['risk_score'],
            'phishing_label': phishing['label'],
            'risk_score': final_risk['risk_score'],
            'risk_classification': final_risk['risk_classification']
        }
    finally:
        try:
            upload_file.file.close()
        except Exception:
            pass
        temp_file.unlink(missing_ok=True)


if __name__ == '__main__':
    ensure_directories()
    print('Generating demo datasets and training models...')
    generate_synthetic_dataset()
    train_model()
    generate_text_dataset()
    train_text_model()
    print(f'Audio model saved to {MODEL_PATH}')
    print(f'Text model saved to {TEXT_MODEL_PATH}')
