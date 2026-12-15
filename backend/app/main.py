
import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import VERCEL_PREVIEW_ORIGIN_REGEX, settings
from app.core.cors import wrap_with_global_cors
from app.database.session import SessionLocal, get_db
from app.services.init_db import init_db
from app.services.proctoring_scheduler import (
    run_proctoring_cleanup_scheduler,
)

from app.routers import (
    auth,
    candidate,
    resumes,
    jobs,
    applications,
    matching,
    interviews,
    assessments,
    recruiter,
    admin,
    notifications,
    question_bank,
    recruiter_assessments,
    candidate_assessments,
    assessment_reviews,
    proctoring,
    support_tickets,
    support_ticket_admin,
    computer_vision,
    assistant,
    recruiter_ai,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
# HTTPX INFO records include complete request URLs. Some providers place
# signatures/API identifiers in query parameters, so keep request URLs out of
# application logs. Provider-specific service code emits sanitized status logs.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger("SkillSphere")


def initialize_startup_data_if_enabled() -> None:
    """Seed initial/reference data only when the environment explicitly allows it.

    Production defaults to disabled. Database schema creation remains the job
    of reviewed Alembic migrations, never application startup.
    """
    if not settings.startup_seeding_enabled:
        logger.info("Startup seeding is disabled; no startup database writes will run.")
        return

    logger.info("Startup seeding is enabled for this environment.")
    db = SessionLocal()
    try:
        init_db(db)
    except Exception:
        logger.exception("Error during database initialization.")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting SkillSphere Backend Application...")
    initialize_startup_data_if_enabled()

    cleanup_task = asyncio.create_task(
        run_proctoring_cleanup_scheduler()
    )

    yield

    logger.info("Shutting down SkillSphere Backend Application...")

    cleanup_task.cancel()

    try:
        await cleanup_task
    except asyncio.CancelledError:
        logger.info("Proctoring cleanup scheduler stopped.")


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Full-stack Career & Job Portal REST API with Resume OCR, "
        "AI Matching, Recruitment Analytics, AI Proctoring "
        "and the SkillSphere Assistant."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

# Candidate profile pictures are intentionally public; resume documents are not.
# Expose only the avatars subdirectory, never the complete uploads directory.
AVATAR_DIR = os.path.join(settings.UPLOAD_DIR, "avatars")
os.makedirs(AVATAR_DIR, exist_ok=True)

# Ensure private directories (recordings and support attachments) are safely created
PRIVATE_RECORDING_DIR = (
    os.path.join(os.path.dirname(os.path.abspath(settings.UPLOAD_DIR)), "private_proctoring_recordings")
)
SUPPORT_ATTACHMENT_DIR = (
    os.path.join(os.path.dirname(os.path.abspath(settings.UPLOAD_DIR)), "private_support_attachments")
)
os.makedirs(PRIVATE_RECORDING_DIR, exist_ok=True)
os.makedirs(SUPPORT_ATTACHMENT_DIR, exist_ok=True)

# Public profile images are served from their isolated directory only.
# Resume files in UPLOAD_DIR's root remain private and use the authenticated
# /api/v1/resumes/{resume_id}/download endpoint.
app.mount(
    "/uploads/avatars",
    StaticFiles(directory=AVATAR_DIR),
    name="public-avatars",
)


api_v1 = settings.API_V1_PREFIX

# EXISTING APPLICATION ROUTERS

app.include_router(auth.router, prefix=api_v1)
app.include_router(candidate.router, prefix=api_v1)
app.include_router(resumes.router, prefix=api_v1)
app.include_router(jobs.router, prefix=api_v1)
app.include_router(applications.router, prefix=api_v1)
app.include_router(matching.router, prefix=api_v1)
app.include_router(interviews.router, prefix=api_v1)
app.include_router(assessments.router, prefix=api_v1)
app.include_router(recruiter.router, prefix=api_v1)
app.include_router(admin.router, prefix=api_v1)
app.include_router(notifications.router, prefix=api_v1)
app.include_router(question_bank.router, prefix=api_v1)

# RECRUITER AND CANDIDATE ASSESSMENTS

app.include_router(
    recruiter_assessments.router,
    prefix=api_v1,
)

app.include_router(
    candidate_assessments.router,
    prefix=api_v1,
)

# MANUAL RECRUITER ASSESSMENT REVIEW

app.include_router(
    assessment_reviews.router,
    prefix=api_v1,
)

# PROCTORING AND COMPUTER VISION

app.include_router(
    proctoring.router,
    prefix=api_v1,
)

app.include_router(
    computer_vision.router,
    prefix=api_v1,
)

app.include_router(
    proctoring.recruiter_router,
    prefix=api_v1,
)

# SUPPORT TICKET SYSTEM

app.include_router(
    support_tickets.router,
    prefix=api_v1,
)

# ADMIN SUPPORT TICKET MANAGEMENT

app.include_router(
    support_ticket_admin.router,
    prefix=api_v1,
)

# LOCAL SKILLSPHERE ASSISTANT AND SEPARATE RECRUITER AI TOOLS

app.include_router(
    assistant.router,
    prefix=api_v1,
)

app.include_router(
    recruiter_ai.router,
    prefix=api_v1,
)

# ROOT / HEALTH ENDPOINTS

@app.get("/", tags=["Health"])
def root():
    return {
        "app": settings.APP_NAME,
        "status": "online",
        "documentation": "/docs",
        "version": "1.0.0",
    }


@app.get("/health", tags=["Health"])
def health_check():
    """Liveness probe: report process health without implying DB readiness."""
    return {"status": "healthy"}


@app.get("/ready", tags=["Health"])
def readiness_check(db: Session = Depends(get_db)):
    """Readiness probe that confirms the database with a read-only query."""
    try:
        # Verify both connectivity and the core application schema. This catches
        # the common case where TiDB is reachable but migrations have not run.
        db.execute(text("SELECT 1 FROM users LIMIT 0"))
    except Exception:
        # Keep driver details out of health responses and avoid leaking config.
        raise HTTPException(
            status_code=503,
            detail={"status": "not_ready", "database": "unavailable"},
        ) from None
    return {
        "status": "ready",
        "database": "connected",
    }


# Wrap the completed FastAPI app so CORS also covers 500 responses generated
# by Starlette's outer ServerErrorMiddleware.
fastapi_app = app

asgi_app = wrap_with_global_cors(
    fastapi_app,
    allow_origins=settings.ALLOWED_CORS_ORIGINS,
    allow_origin_regex=VERCEL_PREVIEW_ORIGIN_REGEX,
)