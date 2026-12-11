"""The assistant stores no member data, so nothing needs removing when an account is deleted."""


def before_user_delete(db, user) -> None:
    return None
