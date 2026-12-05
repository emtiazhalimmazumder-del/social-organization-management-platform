"""Module 2, feature 2: clothes, blankets and other essentials - collection points, inventory and distribution."""
from .cleanup import before_user_delete
from .dashboard import activity, stats
from .router import router
from .seed import seed

ORDER = 5
KEY = "essentials"
TITLE = "Essentials Drive"
DESCRIPTION = "Donate clothes, blankets and essentials at a collection point, or ask for help if you need them."
PAGE = "/features/essentials/"
