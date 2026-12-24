import sys
from pathlib import Path

_APP_DIR = str(Path(__file__).resolve().parent)
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

from fastapi import FastAPI, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from api import attack, auth, dashboard, report, payload, lab, web_scan
from config import get_zap_settings
from core.limiter import limiter
from database import engine
from models import base
from database import get_db
from services.source_analysis import MAX_ARCHIVE_BYTES
from sqlalchemy.orm import Session

base.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Webprobe ai API",
    description=(
        "Backend API for Webprobe ai — security and functional testing for any "
        "website, uploaded archives, and practice labs."
    ),
    version="0.2.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Configure CORS - restrict to known frontend origins via CORS_ORIGINS 
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.middleware("http")
async def reject_oversized_uploads(request: Request, call_next):
    """Reject obviously oversized upload requests before buffering the body."""
    if request.url.path.rstrip("/").endswith("/web-scans/upload"):
        content_length = request.headers.get("content-length")
        if content_length and content_length.isdigit():
            # Allow a small multipart overhead beyond the raw archive limit.
            if int(content_length) > MAX_ARCHIVE_BYTES + (1024 * 1024):
                return JSONResponse(
                    status_code=413,
                    content={"detail": "The uploaded file exceeds the 50 MB upload limit."},
                )
    return await call_next(request)


# Include routers
app.include_router(attack.router)
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(report.router)
app.include_router(payload.router)
app.include_router(lab.router)
app.include_router(web_scan.router)


@app.get("/")
async def root():
    return {"message": "Webprobe ai API"}


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "brand": "Webprobe ai",
        "zap_configured": get_zap_settings().is_configured,
    }


@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    return {
        "database_connected": True,
        "lab_count": db.query(base.Lab).count()
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port="8000")
