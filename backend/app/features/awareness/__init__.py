"""Module 3, feature 5: early marriage awareness, personalised reading suggestions and help finding (Groq)."""
from .cleanup import before_user_delete
from .dashboard import activity, stats
from .router import router
from .seed import seed
from .service import assistant_context

ORDER = 11
KEY = "awareness"
TITLE = "Early Marriage Awareness"
DESCRIPTION = "Learn about the consequences of early marriage and find support."
PAGE = "/features/awareness/"
