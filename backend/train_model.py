from audio_pipeline import generate_text_dataset, train_text_model

if __name__ == '__main__':
    print('Generating synthetic text dataset...')
    generate_text_dataset(num_safe=400, num_phishing=400)
    print('Training phishing text detector (TF-IDF + LogisticRegression)...')
    train_text_model()
    print('Text model saved to backend/models/phishing_text_detector.joblib')
