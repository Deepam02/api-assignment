from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine
from app.routers import notes, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title="Notes API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(notes.router, prefix="/notes")
app.include_router(notes.search_router)


@app.get("/about")
async def about() -> dict:
    return {
        "name": "Deepam Goyal",
        "email": "deepam02goyal@gmail.com",
        "my features": {
            "Note Version History": (
                "Every PUT on a note saves the previous state to a version history table "
                "before overwriting. Owners can view all past versions via GET /notes/{id}/history "
                "and restore any version via POST /notes/{id}/restore/{version_num}. "
                "Chosen because it adds genuine data safety without changing any existing API contract."
            ),
        },
    }
