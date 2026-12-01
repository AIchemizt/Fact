"""FastAPI main application initialization with lifespan management and CORS."""

from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from src.core.config import settings
from src.db.session import init_db
from src.api.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager: initializes database on startup."""
    init_db()
    yield


app = FastAPI(
    title="FACT: Autonomous Financial Intelligence API",
    description=(
        "Production-grade, zero-hallucination extraction engine for SEC Form 10-K filings. "
        "Surrounds DeepSeek Flash with deterministic Python code invariants, multi-agent consensus voting, "
        "and verbatim citation verification."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(router)


@app.get("/", response_class=HTMLResponse, tags=["Home"])
def home():
    """Serve the minimalist landing homepage."""
    template_path = Path(__file__).resolve().parent / "templates" / "home.html"
    if template_path.exists():
        return HTMLResponse(content=template_path.read_text(encoding="utf-8"), status_code=200)
    return HTMLResponse("<h2>FACT Engine Online</h2><p>Visit <a href='/docs'>/docs</a></p>")


@app.get("/dashboard", response_class=HTMLResponse, tags=["Dashboard"])
@app.get("/aurora", response_class=HTMLResponse, tags=["Dashboard"])
def dashboard():
    """Serve the minimalist executive dashboard."""
    template_path = Path(__file__).resolve().parent / "templates" / "index.html"
    if template_path.exists():
        return HTMLResponse(content=template_path.read_text(encoding="utf-8"), status_code=200)
    return HTMLResponse("<h2>FACT Engine Online</h2><p>Visit <a href='/docs'>/docs</a></p>")


@app.get("/radar", response_class=HTMLResponse, tags=["Screener"])
@app.get("/screener", response_class=HTMLResponse, tags=["Screener"])
def radar_screener():
    """Serve the Market Risk Radar semantic vector screener."""
    template_path = Path(__file__).resolve().parent / "templates" / "radar.html"
    if template_path.exists():
        return HTMLResponse(content=template_path.read_text(encoding="utf-8"), status_code=200)
    return HTMLResponse("<h2>FACT Radar Screener Online</h2><p>Visit <a href='/docs'>/docs</a></p>")
