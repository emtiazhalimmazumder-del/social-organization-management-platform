"""Sales and expenses are the organization's records, so they stay when the person who entered them leaves.
The link to the account is set to empty by the database, which is all that is needed."""


def before_user_delete(db, user) -> None:
    return None
