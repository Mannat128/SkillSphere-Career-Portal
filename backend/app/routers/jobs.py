
from typing import Optional, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc, asc

from app.database.session import get_db
from app.core.dependencies import get_current_candidate
from app.core.exceptions import NotFoundException
from app.models.candidate import Candidate
from app.models.job import Job, JobSkill, SavedJob, JobStatusEnum
from app.models.recruiter import Company
from app.models.skill import Skill
from app.schemas.job import JobResponse, JobListResponse


router = APIRouter(prefix="/jobs", tags=["Jobs & Search"])


@router.get("", response_model=JobListResponse)
def search_jobs(
    keyword: Optional[str] = Query(None, description="Search keyword in title or description"),
    location: Optional[str] = Query(None, description="Filter by location"),
    experience_level: Optional[str] = Query(None, description="Filter by experience level"),
    employment_type: Optional[str] = Query(None, description="Filter by employment type"),
    skill: Optional[str] = Query(None, description="Filter by required skill name"),
    sort_by: str = Query("newest", description="Sorting: newest, salary_high, salary_low"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    """Search published jobs with filters, pagination and sorting."""
    query = db.query(Job).filter(Job.status == JobStatusEnum.PUBLISHED)

    if keyword and keyword.strip():
        term = f"%{keyword.strip()}%"
        query = query.join(Job.company).filter(
            or_(
                Job.title.ilike(term),
                Job.description.ilike(term),
                Company.name.ilike(term)
            )
        )

    if location and location.strip():
        query = query.filter(Job.location.ilike(f"%{location.strip()}%"))

    if experience_level and experience_level.strip():
        query = query.filter(Job.experience_level.ilike(experience_level.strip()))

    if employment_type and employment_type.strip():
        query = query.filter(Job.employment_type.ilike(employment_type.strip()))

    if skill and skill.strip():
        query = query.join(Job.required_skills).join(JobSkill.skill).filter(
            Skill.name.ilike(skill.strip())
        )

    total = query.distinct().count()

    if sort_by == "salary_high":
        query = query.order_by(desc(Job.max_salary))
    elif sort_by == "salary_low":
        query = query.order_by(asc(Job.min_salary))
    else:
        query = query.order_by(desc(Job.created_at))

    offset = (page - 1) * page_size
    jobs = query.distinct().offset(offset).limit(page_size).all()
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    items = []
    for j in jobs:
        skill_names = [js.skill.name for js in j.required_skills if js.skill]
        items.append({
            "id": j.id,
            "recruiter_id": j.recruiter_id,
            "company_id": j.company_id,
            "title": j.title,
            "description": j.description,
            "location": j.location,
            "employment_type": j.employment_type,
            "experience_level": j.experience_level,
            "min_salary": float(j.min_salary) if j.min_salary else None,
            "max_salary": float(j.max_salary) if j.max_salary else None,
            "salary_currency": j.salary_currency,
            "responsibilities": j.responsibilities,
            "qualifications": j.qualifications,
            "status": j.status,
            "application_deadline": j.application_deadline,
            "created_at": j.created_at,
            "company": j.company,
            "required_skills": skill_names,
            "total_applicants": len(j.applications)
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages
    }


@router.get("/saved", response_model=List[JobResponse])
@router.get("/saved/all", response_model=List[JobResponse])
def get_saved_jobs(
    candidate: Candidate = Depends(get_current_candidate),
    db: Session = Depends(get_db)
):
    """Retrieve all bookmarked jobs for the current candidate."""
    saved = db.query(SavedJob).filter(
        SavedJob.candidate_id == candidate.id
    ).all()

    results = []
    for s in saved:
        j = s.job
        skill_names = [js.skill.name for js in j.required_skills if js.skill]

        results.append({
            "id": j.id,
            "recruiter_id": j.recruiter_id,
            "company_id": j.company_id,
            "title": j.title,
            "description": j.description,
            "location": j.location,
            "employment_type": j.employment_type,
            "experience_level": j.experience_level,
            "min_salary": float(j.min_salary) if j.min_salary else None,
            "max_salary": float(j.max_salary) if j.max_salary else None,
            "salary_currency": j.salary_currency,
            "responsibilities": j.responsibilities,
            "qualifications": j.qualifications,
            "status": j.status,
            "application_deadline": j.application_deadline,
            "created_at": j.created_at,
            "company": j.company,
            "required_skills": skill_names,
            "total_applicants": len(j.applications),
            "is_saved": True
        })

    return results


@router.get("/recommended")
def get_recommended_jobs(
    limit: int = Query(5, ge=1, le=20),
    candidate: Candidate = Depends(get_current_candidate),
    db: Session = Depends(get_db)
):
    """Retrieve skill-matched job recommendations scored specifically for the current candidate."""
    candidate_skills = {
        cs.skill.name.lower(): (cs.proficiency or "Intermediate")
        for cs in candidate.skills
        if cs.skill
    }

    from app.models.candidate import JobAlertPreference
    pref = db.query(JobAlertPreference).filter(
        JobAlertPreference.candidate_id == candidate.id,
        JobAlertPreference.is_active == True
    ).first()

    pref_keywords = [k.strip().lower() for k in (pref.keywords or "").split(",") if k.strip()] if pref else []
    pref_location = (pref.preferred_location or "").strip().lower() if pref else ""

    published_jobs = db.query(Job).filter(
        Job.status == JobStatusEnum.PUBLISHED
    ).order_by(desc(Job.created_at)).all()

    scored_jobs = []
    for job in published_jobs:
        job_skills = [js.skill.name for js in job.required_skills if js.skill]
        job_skills_lower = {s.lower() for s in job_skills}

        matched_skills = [s for s in job_skills if s.lower() in candidate_skills]
        missing_skills = [s for s in job_skills if s.lower() not in candidate_skills]

        # 1. Skill coverage score (up to 70 pts)
        if job_skills_lower:
            skill_score = (len(matched_skills) / len(job_skills_lower)) * 70.0
        else:
            skill_score = 45.0

        # 2. Location alignment score (up to 15 pts)
        job_loc = (job.location or "").lower()
        if "remote" in job_loc:
            loc_score = 15.0
        elif pref_location and (pref_location in job_loc or job_loc in pref_location):
            loc_score = 15.0
        else:
            loc_score = 5.0

        # 3. Title / Keyword alignment score (up to 15 pts)
        keyword_score = 0.0
        job_title_lower = (job.title or "").lower()
        for kw in pref_keywords:
            if kw in job_title_lower:
                keyword_score = 15.0
                break
        if not keyword_score and any(sk in job_title_lower for sk in candidate_skills):
            keyword_score = 10.0

        final_score = int(round(min(100.0, max(15.0, skill_score + loc_score + keyword_score))))

        scored_jobs.append({
            "id": job.id,
            "recruiter_id": job.recruiter_id,
            "company_id": job.company_id,
            "title": job.title,
            "description": job.description,
            "location": job.location,
            "employment_type": job.employment_type,
            "experience_level": job.experience_level,
            "min_salary": float(job.min_salary) if job.min_salary else None,
            "max_salary": float(job.max_salary) if job.max_salary else None,
            "salary_currency": job.salary_currency,
            "status": job.status,
            "created_at": job.created_at,
            "company": job.company,
            "required_skills": job_skills,
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
            "match_score": final_score,
            "total_applicants": len(job.applications)
        })

    scored_jobs.sort(key=lambda j: (j["match_score"], j["created_at"]), reverse=True)

    return {
        "items": scored_jobs[:limit],
        "total": len(scored_jobs),
        "candidate_skills_count": len(candidate_skills)
    }


@router.get("/{job_id}", response_model=JobResponse)
def get_job_detail(
    job_id: int,
    db: Session = Depends(get_db)
):
    """View full job description and requirements."""
    job = db.query(Job).filter(
        Job.id == job_id,
        Job.status == JobStatusEnum.PUBLISHED,
    ).first()

    if not job:
        raise NotFoundException("Job")

    skill_names = [js.skill.name for js in job.required_skills if js.skill]

    return {
        "id": job.id,
        "recruiter_id": job.recruiter_id,
        "company_id": job.company_id,
        "title": job.title,
        "description": job.description,
        "location": job.location,
        "employment_type": job.employment_type,
        "experience_level": job.experience_level,
        "min_salary": float(job.min_salary) if job.min_salary else None,
        "max_salary": float(job.max_salary) if job.max_salary else None,
        "salary_currency": job.salary_currency,
        "responsibilities": job.responsibilities,
        "qualifications": job.qualifications,
        "status": job.status,
        "application_deadline": job.application_deadline,
        "created_at": job.created_at,
        "company": job.company,
        "required_skills": skill_names,
        "total_applicants": len(job.applications)
    }


@router.post("/{job_id}/save")
def bookmark_job(
    job_id: int,
    candidate: Candidate = Depends(get_current_candidate),
    db: Session = Depends(get_db)
):
    """Save / bookmark a job to candidate's wishlist."""
    job = db.query(Job).filter(
        Job.id == job_id,
        Job.status == JobStatusEnum.PUBLISHED,
    ).first()

    if not job:
        raise NotFoundException("Job")

    existing = db.query(SavedJob).filter(
        SavedJob.candidate_id == candidate.id,
        SavedJob.job_id == job_id
    ).first()

    if not existing:
        saved = SavedJob(candidate_id=candidate.id, job_id=job_id)
        db.add(saved)
        db.commit()

    return {"message": "Job bookmarked successfully"}


@router.delete("/{job_id}/save")
def remove_bookmark(
    job_id: int,
    candidate: Candidate = Depends(get_current_candidate),
    db: Session = Depends(get_db)
):
    """Remove bookmark from candidate's saved jobs."""
    saved = db.query(SavedJob).filter(
        SavedJob.candidate_id == candidate.id,
        SavedJob.job_id == job_id
    ).first()

    if saved:
        db.delete(saved)
        db.commit()

    return {"message": "Job bookmark removed"}
