"""Module 3, feature 3: income-generating projects with sales, expenses and profit tracking."""
from .cleanup import before_user_delete
from .dashboard import activity, stats
from .router import router
from .seed import seed
from .service import assistant_context

ORDER = 9
KEY = "income"
TITLE = "Income Projects"
DESCRIPTION = "Handicraft sales and skill-development programmes, with sales, expenses and profit."
PAGE = "/features/income/"
