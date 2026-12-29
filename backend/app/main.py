
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.routes.documents import router as document_router
from backend.app.extras import router as extra_router, require_login

app = FastAPI(
    title="AI-Based Knowledge Retrieval Platform",
    description="Backend API for document ingestion and knowledge retrieval",
    version="1.0.0"
)

app.middleware("http")(require_login)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://nexusai-rdpc.onrender.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Knowledge Retrieval Platform Backend is running!"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


app.include_router(document_router)
app.include_router(extra_router)


# Serve the built website from the same address when it exists (deployment)
from pathlib import Path
from fastapi.staticfiles import StaticFiles

_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _dist.exists():
    app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", "") != "/"]
    app.mount("/", StaticFiles(directory=_dist, html=True), name="site")


# Load the embedding model at startup so the first upload or question is not slow
import threading
from backend.app.services import embedding_service as _embed

for _loader in [v for v in vars(_embed).values() if callable(v) and hasattr(v, "cache_info")]:
    threading.Thread(target=_loader, daemon=True).start()
