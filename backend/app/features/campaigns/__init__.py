"""Module 2, feature 1: money donation campaigns, donation tracking and reports."""
from .dashboard import activity, stats
from .router import router
from .seed import seed

ORDER = 4
KEY = "campaigns"
TITLE = "Donation Campaigns"
DESCRIPTION = "Donate money to social campaigns, follow the fundraising progress and see donation reports."
PAGE = "/features/campaigns/"
