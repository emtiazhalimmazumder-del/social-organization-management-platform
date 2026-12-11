"""Lets an admin check that the AI keys really work."""
from fastapi import APIRouter, Depends

from ..core.ai import AIError, gemini, gemini_enabled, groq, groq_enabled
from ..core.config import settings
from ..core.deps import require_admin
from ..core.ratelimit import RateLimit
from ..models import User

router = APIRouter(prefix="/ai", tags=["AI services"])

QUESTION = "Reply with the single word: ready"


def probe(enabled: bool, ask, model: str) -> dict:
    result = {"configured": enabled, "model": model, "ok": False, "message": "Not set up: the key is empty in .env"}
    if not enabled:
        return result
    try:
        answer = ask()
        result.update(ok=True, message="Working. The service answered: " + str(answer).strip()[:60])
    except AIError as error:
        result["message"] = error.message + (f" The service said: {error.detail}" if error.detail else "")
    return result


@router.get("/check", dependencies=[Depends(RateLimit(10, 600))])
def check_ai_services(_: User = Depends(require_admin)):
    """Sends one tiny question to each service. The answer shows any real error, such as a wrong key or model."""
    return {
        "gemini": probe(gemini_enabled(), lambda: gemini("TASK: ai_check. Answer briefly.", QUESTION, max_tokens=200),
                        f"{settings.gemini_model} ({settings.gemini_api_style})"),
        "groq": probe(groq_enabled(), lambda: groq("TASK: ai_check. Answer briefly.", QUESTION, max_tokens=200),
                      settings.groq_model),
    }
