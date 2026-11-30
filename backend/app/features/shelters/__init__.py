"""Feature 2: disaster shelters on a map, emergency assistance, weather and preparedness alerts."""
from .dashboard import activity, stats
from .router import router
from .seed import seed

ORDER = 2
KEY = "shelters"
TITLE = "Disaster Shelters"
DESCRIPTION = "Find nearby shelters, request emergency assistance and follow weather and disaster alerts."
PAGE = "/features/shelters/"
