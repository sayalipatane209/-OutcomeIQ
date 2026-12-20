from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.api import academic, assessments, attainment, auth, mapping, ml, ocr, operations, reports
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title="OutcomeIQ API",
    description="AI-Based CO-PO Mapping System Using R Language with Cloud Storage and Automation to Find Attainment Level",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.state.limiter = auth.limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(academic.router, prefix="/api")
app.include_router(assessments.router, prefix="/api")
app.include_router(ocr.router, prefix="/api")
app.include_router(mapping.router, prefix="/api")
app.include_router(attainment.router, prefix="/api")
app.include_router(ml.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(operations.router, prefix="/api")


@app.get("/")
def root():
    return {
        "application": settings.APP_NAME,
        "tagline": "Transforming Academic Data into Intelligent Outcomes",
        "docs": "/docs",
        "health": "/api/health",
    }
