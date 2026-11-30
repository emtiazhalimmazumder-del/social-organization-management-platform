from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .core.config import PROJECT_DIR
from .core.features import load_features
from .routers import auth, site, users

app = FastAPI(title="Social Organization Management Platform")

for router in (auth.router, users.router, site.router):
    app.include_router(router, prefix="/api")

for feature in load_features():
    app.include_router(feature.router, prefix="/api")

# The website itself. This must stay last so that /api routes are matched first.
app.mount("/", StaticFiles(directory=PROJECT_DIR / "frontend" / "public", html=True), name="website")
