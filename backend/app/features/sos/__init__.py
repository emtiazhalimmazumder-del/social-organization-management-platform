"""Feature 3: emergency SOS alerts, volunteer e-mail notification and coordination."""
from .cleanup import before_user_delete
from .dashboard import activity, stats
from .router import router
from .seed import seed

ORDER = 3
KEY = "sos"
TITLE = "Emergency SOS"
DESCRIPTION = "Send an SOS with your location. Volunteers are notified and coordinate help."
PAGE = "/features/sos/"
