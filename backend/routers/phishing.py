from fastapi import APIRouter
from schemas import TextAnalysisRequest, TextAnalysisResponse
from audio_pipeline import analyze_phishing_text

router = APIRouter(
    prefix="/analyze-text",
    tags=["Phishing Detection"]
)

@router.post("/", response_model=TextAnalysisResponse)
async def analyze_text(request: TextAnalysisRequest):
    analysis = analyze_phishing_text(request.text)
    return {"label": analysis['label'], "risk_score": analysis['risk_score']}
