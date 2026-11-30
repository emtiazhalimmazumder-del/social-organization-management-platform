"""Feature 1: blood donors, blood requests and e-mail notifications."""
from .cleanup import before_user_delete
from .dashboard import activity, stats
from .router import router
from .seed import seed

ORDER = 1
KEY = "blood"
TITLE = "Blood Donation"
DESCRIPTION = "Register as a donor, post a blood request and find suitable donors near you."
PAGE = "/features/blood/"
