from fastapi import APIRouter, HTTPException, status

from app.schemas.transliteration import TransliterationRequest, TransliterationResponse
from app.services import transliteration_service

router = APIRouter(prefix="/transliterate", tags=["Transliteration"])


@router.post("", response_model=TransliterationResponse)
def transliterate(request: TransliterationRequest):
    """
    Transliterate romanised Indian-language input into its native script.

    - **text**: Input string (Tanglish, Hinglish, native script, or English).
    - **target_language**: `"ta"` for Tamil, `"hi"` for Hindi.

    Behaviour:
    - Tanglish / Hinglish → converted to Tamil / Hindi script.
    - Text already in the target script → returned unchanged.
    - Plain English (ASCII-only) → returned unchanged.
    - Empty input → returned unchanged.
    """
    result = transliteration_service.transliterate(
        text=request.text,
        target_language=request.target_language,
    )

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=result.get("message", "Transliteration failed."),
        )

    return TransliterationResponse(
        success=True,
        original_text=result["original_text"],
        transliterated_text=result["transliterated_text"],
        target_language=result["target_language"],
    )
