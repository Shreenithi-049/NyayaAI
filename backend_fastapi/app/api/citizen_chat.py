from threading import Lock
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.middleware.auth import require_role
from app.models.user import Role, User
from app.schemas.citizen_chat import CitizenChatRequest, CitizenChatResponse
from app.services.chat_model_service import ChatModelOverloaded, ChatModelQuotaExceeded, ChatModelThrottled, ChatModelUnavailable
from app.services.citizen_chat_service import answer_turn

router = APIRouter(prefix="/citizen", tags=["Citizen Chat"])
_require_citizen = require_role(Role.CIVILIAN)
_usage_lock = Lock()
_usage: dict[int, int] = {}
_usage_minute = -1


def _check_rate_limit(user_id: int) -> None:
    global _usage_minute
    with _usage_lock:
        minute = int(monotonic() // 60)
        if minute != _usage_minute:
            _usage.clear()
            _usage_minute = minute
        used = _usage.get(user_id, 0)
        if used >= get_settings().CITIZEN_CHAT_REQUESTS_PER_MINUTE:
            raise HTTPException(status_code=429, detail="Chat request limit reached.")
        _usage[user_id] = used + 1


@router.post("/chat", response_model=CitizenChatResponse)
def citizen_chat(
    request: CitizenChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(_require_citizen),
) -> CitizenChatResponse:
    return _respond(request, db, user)


@router.post("/assistant", response_model=CitizenChatResponse)
def assistant(request: CitizenChatRequest, db: Session = Depends(get_db),
              user: User = Depends(require_role(Role.CIVILIAN, Role.LAWYER, Role.JUDGE))):
    return _respond(request, db, user)


def _respond(request, db, user):
    _check_rate_limit(user.id)
    try:
        return answer_turn(db, request, user.role.value)
    except ChatModelQuotaExceeded:
        raise HTTPException(status_code=429, detail="Chat provider API quota is exhausted.") from None
    except ChatModelThrottled:
        raise HTTPException(status_code=429, detail="Chat provider is busy.") from None
    except ChatModelOverloaded:
        raise HTTPException(status_code=503, detail="Chat provider is temporarily unavailable. Please retry shortly.") from None
    except ChatModelUnavailable:
        raise HTTPException(status_code=503, detail="Chat generation is unavailable.") from None
