"""Module 3, feature 4: tree plantation campaigns, planted-tree records with photos, and species identification (Google Gemini)."""
from .cleanup import before_user_delete
from .dashboard import activity, stats
from .router import router
from .seed import seed
from .service import assistant_context

ORDER = 10
KEY = "trees"
TITLE = "Tree Plantation"
DESCRIPTION = "Join planting campaigns, register the trees you plant with a photo and follow our progress."
PAGE = "/features/trees/"
