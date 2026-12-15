"""Application setup and router registration."""

from contextlib import asynccontextmanager

import ai_service

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from routers.pages import router as pages_router
from routers.shared import BASE_DIR
from routers.sessions import router as sessions_router
from routers.symbols import router as symbols_router
from routers.users import router as users_router
from routers.vocabulary import router as vocabulary_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Flush pending Langfuse events when the application shuts down."""
    try:
        yield
    finally:
        ai_service.flush_langfuse()


app = FastAPI(lifespan=lifespan)

# Include the routers
app.include_router(pages_router)
app.include_router(users_router)
app.include_router(symbols_router)
app.include_router(vocabulary_router)
app.include_router(sessions_router)


app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@app.get("/users/{user_id}/progression", include_in_schema=False)
def show_progression():
    """
    Displays the user's progress information
    """
    pass


@app.get("/users/{user_id}/reports", include_in_schema=False)
def show_reports():
    """
    Displays the user's reports
    """
    pass
