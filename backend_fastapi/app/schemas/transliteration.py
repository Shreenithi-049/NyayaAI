from pydantic import BaseModel
from typing import Literal


class TransliterationRequest(BaseModel):
    text: str
    target_language: Literal["ta", "hi"]


class TransliterationResponse(BaseModel):
    success: bool
    original_text: str
    transliterated_text: str
    target_language: str
