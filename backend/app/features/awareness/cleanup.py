"""Articles and support resources belong to the organization, so nothing needs removing when a member leaves.
The link to the author's account is set to empty by the database."""


def before_user_delete(db, user) -> None:
    return None
