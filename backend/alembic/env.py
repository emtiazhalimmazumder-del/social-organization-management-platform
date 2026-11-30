from alembic import context
from sqlalchemy import create_engine

from app import models  # noqa: F401  (registers the User table)
from app.core.config import settings
from app.core.database import Base
from app.core.features import load_features

load_features()  # registers the tables of every feature

with create_engine(settings.sqlalchemy_url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
