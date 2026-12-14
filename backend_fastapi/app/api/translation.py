from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.services.cached_translation_service import translate_cached
from app.middleware.auth import get_current_user
from app.services.translation_service import TranslationBusy, TranslationTimedOut, TranslationUnavailable

router = APIRouter(prefix="/translation", tags=["Translation"])


class TranslationRequest(BaseModel):
    private: bool = False
    texts: list[str] = Field(min_length=1, max_length=16)
    source_language: Literal["auto", "en", "ta", "hi"] = "auto"
    target_language: Literal["en", "ta", "hi"]
    protected_terms: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]] = Field(default_factory=list, max_length=40)


class TranslationResponse(BaseModel):
    translations: list[str]
    target_language: Literal["en", "ta", "hi"]


@router.post("", response_model=TranslationResponse)
def translate(
    request: TranslationRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranslationResponse:
    try:
        translations = translate_cached(
            None if request.private else db.get_bind(), user.id, request.texts, request.target_language,
            request.source_language, request.protected_terms,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except TranslationBusy:
        raise HTTPException(status_code=503, detail="Local translation is busy.") from None
    except TranslationTimedOut:
        raise HTTPException(status_code=504, detail="Local translation timed out.") from None
    except TranslationUnavailable:
        raise HTTPException(status_code=503, detail="Local translation is unavailable.") from None
    return TranslationResponse(translations=translations, target_language=request.target_language)
