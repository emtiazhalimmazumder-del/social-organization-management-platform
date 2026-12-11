"""Tidying up when a member account is deleted: their photos are removed from the server."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.uploads import delete_image
from .models import PlantedTree, TreeCheck


def before_user_delete(db: Session, user) -> None:
    """The rows go with the account (database cascade). This removes the photo files, which the database cannot do.
    Photos added to other people's trees by this member are removed too."""
    photos = list(db.scalars(select(PlantedTree.photo).where(PlantedTree.user_id == user.id)))
    own_trees = select(PlantedTree.id).where(PlantedTree.user_id == user.id)
    photos += list(db.scalars(select(TreeCheck.photo).where(TreeCheck.photo.is_not(None),
                                                            (TreeCheck.user_id == user.id) | TreeCheck.tree_id.in_(own_trees))))
    for photo in photos:
        delete_image(photo)
