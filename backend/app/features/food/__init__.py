"""Module 2, feature 3: leftover food from restaurants, collected and delivered by volunteers."""
from .cleanup import before_user_delete
from .dashboard import activity, stats
from .router import router
from .seed import seed

ORDER = 6
KEY = "food"
TITLE = "Food Rescue"
DESCRIPTION = "Restaurants share leftover food, and volunteers collect it and deliver it to people who need a meal."
PAGE = "/features/food/"
