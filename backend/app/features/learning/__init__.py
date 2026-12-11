"""Module 3, feature 1: educational materials, seminars and competitions, and AI quizzes (Google Gemini)."""
from .cleanup import before_user_delete
from .dashboard import activity, stats
from .router import router
from .seed import seed
from .service import assistant_context

ORDER = 7
KEY = "learning"
TITLE = "Learning Hub"
DESCRIPTION = "Educational materials, seminars and competitions, and AI quizzes that adapt to how you are doing."
PAGE = "/features/learning/"
