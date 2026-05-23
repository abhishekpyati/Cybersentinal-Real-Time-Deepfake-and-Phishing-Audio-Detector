from fastapi import APIRouter, UploadFile, File, HTTPException
from schemas import AudioAnalysisResponse
from audio_pipeline import analyze_uploaded_audio

router = APIRouter(
    prefix="/analyze-audio",
    tags=["Audio Analysis"]
)

@router.post("/", response_model=AudioAnalysisResponse)
async def analyze_audio(file: UploadFile = File(...)):
    if not (file.filename.lower().endswith('.wav') or file.filename.lower().endswith('.mp3')):
        raise HTTPException(status_code=400, detail="Invalid file type. Only .wav and .mp3 files are allowed.")

    try:
        return analyze_uploaded_audio(file)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'Audio analysis failed: {exc}')
