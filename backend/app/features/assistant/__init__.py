"""Module 3, feature 6: an AI chatbot (Google Gemini) that answers questions about the organization and guides visitors to the right service."""
from .cleanup import before_user_delete
from .dashboard import activity, stats
from .router import router
from .seed import seed

ORDER = 12
KEY = "assistant"
TITLE = "Ask the Assistant"
DESCRIPTION = "Ask about our projects, events, donations and volunteering, and get pointed to the right service."
PAGE = "/features/assistant/"
