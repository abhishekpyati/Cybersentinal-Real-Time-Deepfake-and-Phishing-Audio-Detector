from pathlib import Path
from audio_pipeline import analyze_uploaded_audio

class MockUpload:
    def __init__(self, path):
        self.filename = path.name
        self.file = open(path, 'rb')

path = Path(__file__).resolve().parent.parent / 'dataset' / 'real' / 'real_001.wav'
print('Testing with', path)
upload = MockUpload(path)
try:
    result = analyze_uploaded_audio(upload)
    print('Result ok', result)
finally:
    upload.file.close()
