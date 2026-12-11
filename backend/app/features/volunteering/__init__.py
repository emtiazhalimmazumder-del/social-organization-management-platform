"""Module 3, feature 2: volunteer activities, hours, group chat and AI activity suggestions (Groq)."""
from .cleanup import before_user_delete
from .dashboard import activity, stats
from .router import router
from .seed import seed
from .service import assistant_context

ORDER = 8
KEY = "volunteering"
TITLE = "Volunteering"
DESCRIPTION = "Register for activities, track your volunteer hours, chat with other volunteers and get activity ideas."
PAGE = "/features/volunteering/"
