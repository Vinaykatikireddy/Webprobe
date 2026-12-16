from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from api import attack, auth, dashboard, report, payload, lab
from core.limiter import limiter
from database import engine
from models import base
from database import get_db
from sqlalchemy.orm import Session

base.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AI-Powered Attack Simulation Platform API",
    description="Backend API for educational cybersecurity training platform",
    version="0.1.0",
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

# Include routers
app.include_router(attack.router)
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(report.router)
app.include_router(payload.router)
app.include_router(lab.router)


@app.get("/")
async def root():
    return {"message": "AI-Powered Attack Simulation Platform API"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}

@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    return {
        "database_connected": True,
        "lab_count": db.query(base.Lab).count()
    }

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port="8000")
