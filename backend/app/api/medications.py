"""
Medication tracking API endpoints
"""
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, desc
from sqlalchemy.orm import selectinload
from pydantic import BaseModel, Field

from app.db.database import get_db
from app.models.user import User
from app.models.medication import MedicationCourse, DoseEvent, SymptomLog, AdverseEvent, AdherenceStatus, SeverityLevel
from app.api.auth import get_current_user

router = APIRouter()


class MedicationCourseCreate(BaseModel):
    drug_name: str
    generic_name: Optional[str] = None
    active_substance: Optional[str] = None
    atc_code: Optional[str] = None
    is_antibiotic: bool = False
    antibiotic_class: Optional[str] = None
    
    strength: Optional[str] = None
    form: Optional[str] = None
    route: Optional[str] = None
    dose_amount: Optional[float] = None
    dose_unit: Optional[str] = None
    frequency_per_day: Optional[int] = None
    
    prescribed_days: Optional[int] = None
    start_date: datetime
    end_date: Optional[datetime] = None
    
    prescriber_name: Optional[str] = None
    prescriber_specialty: Optional[str] = None
    indication: Optional[str] = None
    notes: Optional[str] = None


class MedicationCourseResponse(BaseModel):
    id: int
    drug_name: str
    generic_name: Optional[str]
    is_antibiotic: bool
    antibiotic_class: Optional[str]
    strength: Optional[str]
    form: Optional[str]
    frequency_per_day: Optional[int]
    start_date: datetime
    end_date: Optional[datetime]
    is_completed: bool
    prescriber_name: Optional[str]
    indication: Optional[str]
    created_at: datetime


class DoseEventCreate(BaseModel):
    medication_course_id: int
    scheduled_time: datetime
    actual_time: Optional[datetime] = None
    status: AdherenceStatus = AdherenceStatus.TAKEN
    dose_taken: Optional[float] = None
    dose_unit: Optional[str] = None
    taken_with_food: Optional[bool] = None
    notes: Optional[str] = None


class DoseEventResponse(BaseModel):
    id: int
    medication_course_id: int
    scheduled_time: datetime
    actual_time: Optional[datetime]
    status: AdherenceStatus
    dose_taken: Optional[float]
    dose_unit: Optional[str]
    taken_with_food: Optional[bool]
    notes: Optional[str]
    created_at: datetime


class SymptomLogCreate(BaseModel):
    symptom_name: str
    severity: SeverityLevel
    description: Optional[str] = None
    onset_time: datetime
    duration_hours: Optional[int] = None
    related_to_medication: bool = False
    medication_course_id: Optional[int] = None


class SymptomLogResponse(BaseModel):
    id: int
    symptom_name: str
    severity: SeverityLevel
    description: Optional[str]
    onset_time: datetime
    duration_hours: Optional[int]
    related_to_medication: bool
    medication_course_id: Optional[int]
    created_at: datetime


class AdverseEventCreate(BaseModel):
    medication_course_id: int
    event_name: str
    severity: SeverityLevel
    description: Optional[str] = None
    onset_time: datetime
    resolution_time: Optional[datetime] = None
    medication_stopped: bool = False
    healthcare_contacted: bool = False
    hospitalization_required: bool = False
    causality_assessment: Optional[str] = None


class AdverseEventResponse(BaseModel):
    id: int
    medication_course_id: int
    event_name: str
    severity: SeverityLevel
    description: Optional[str]
    onset_time: datetime
    resolution_time: Optional[datetime]
    medication_stopped: bool
    healthcare_contacted: bool
    hospitalization_required: bool
    causality_assessment: Optional[str]
    created_at: datetime


class AntibioticSummary(BaseModel):
    courses_last_12_months: int
    courses_last_6_months: int
    antibiotic_classes_used: List[str]
    most_recent_course: Optional[datetime]
    overuse_alerts: List[str]


@router.post("/courses", response_model=MedicationCourseResponse)
async def create_medication_course(
    course_data: MedicationCourseCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create new medication course"""
    
    course = MedicationCourse(
        user_id=current_user.id,
        **course_data.dict(),
        source="manual"
    )
    
    db.add(course)
    await db.commit()
    await db.refresh(course)
    
    return course


@router.get("/courses", response_model=List[MedicationCourseResponse])
async def get_medication_courses(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, le=100),
    is_antibiotic: Optional[bool] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get user's medication courses"""
    
    query = select(MedicationCourse).filter(MedicationCourse.user_id == current_user.id)
    
    if is_antibiotic is not None:
        query = query.filter(MedicationCourse.is_antibiotic == is_antibiotic)
    
    if start_date:
        query = query.filter(MedicationCourse.start_date >= start_date)
    
    if end_date:
        query = query.filter(MedicationCourse.start_date <= end_date)
    
    query = query.order_by(desc(MedicationCourse.start_date)).offset(skip).limit(limit)
    
    result = await db.execute(query)
    courses = result.scalars().all()
    
    return courses


@router.get("/courses/{course_id}", response_model=MedicationCourseResponse)
async def get_medication_course(
    course_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get specific medication course"""
    
    result = await db.execute(
        select(MedicationCourse).filter(
            and_(
                MedicationCourse.id == course_id,
                MedicationCourse.user_id == current_user.id
            )
        )
    )
    course = result.scalar_one_or_none()
    
    if not course:
        raise HTTPException(status_code=404, detail="Medication course not found")
    
    return course


@router.put("/courses/{course_id}/complete")
async def complete_medication_course(
    course_id: int,
    completion_reason: str = "finished",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Mark medication course as completed"""
    
    result = await db.execute(
        select(MedicationCourse).filter(
            and_(
                MedicationCourse.id == course_id,
                MedicationCourse.user_id == current_user.id
            )
        )
    )
    course = result.scalar_one_or_none()
    
    if not course:
        raise HTTPException(status_code=404, detail="Medication course not found")
    
    course.is_completed = True
    course.completion_reason = completion_reason
    course.actual_end_date = datetime.utcnow()
    course.updated_at = datetime.utcnow()
    
    await db.commit()
    
    return {"message": "Medication course completed"}


@router.post("/dose-events", response_model=DoseEventResponse)
async def create_dose_event(
    dose_data: DoseEventCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Record dose event"""
    
    # Verify medication course belongs to user
    result = await db.execute(
        select(MedicationCourse).filter(
            and_(
                MedicationCourse.id == dose_data.medication_course_id,
                MedicationCourse.user_id == current_user.id
            )
        )
    )
    course = result.scalar_one_or_none()
    
    if not course:
        raise HTTPException(status_code=404, detail="Medication course not found")
    
    dose_event = DoseEvent(**dose_data.dict())
    
    db.add(dose_event)
    await db.commit()
    await db.refresh(dose_event)
    
    return dose_event


@router.get("/dose-events", response_model=List[DoseEventResponse])
async def get_dose_events(
    medication_course_id: Optional[int] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get dose events"""
    
    # Build base query with user's medication courses
    query = select(DoseEvent).join(MedicationCourse).filter(
        MedicationCourse.user_id == current_user.id
    )
    
    if medication_course_id:
        query = query.filter(DoseEvent.medication_course_id == medication_course_id)
    
    if start_date:
        query = query.filter(DoseEvent.scheduled_time >= start_date)
    
    if end_date:
        query = query.filter(DoseEvent.scheduled_time <= end_date)
    
    query = query.order_by(desc(DoseEvent.scheduled_time)).offset(skip).limit(limit)
    
    result = await db.execute(query)
    events = result.scalars().all()
    
    return events


@router.post("/symptoms", response_model=SymptomLogResponse)
async def create_symptom_log(
    symptom_data: SymptomLogCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Record symptom log"""
    
    if symptom_data.medication_course_id:
        # Verify medication course belongs to user
        result = await db.execute(
            select(MedicationCourse).filter(
                and_(
                    MedicationCourse.id == symptom_data.medication_course_id,
                    MedicationCourse.user_id == current_user.id
                )
            )
        )
        course = result.scalar_one_or_none()
        
        if not course:
            raise HTTPException(status_code=404, detail="Medication course not found")
    
    symptom_log = SymptomLog(
        user_id=current_user.id,
        **symptom_data.dict()
    )
    
    db.add(symptom_log)
    await db.commit()
    await db.refresh(symptom_log)
    
    return symptom_log


@router.post("/adverse-events", response_model=AdverseEventResponse)
async def create_adverse_event(
    event_data: AdverseEventCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Record adverse event"""
    
    # Verify medication course belongs to user
    result = await db.execute(
        select(MedicationCourse).filter(
            and_(
                MedicationCourse.id == event_data.medication_course_id,
                MedicationCourse.user_id == current_user.id
            )
        )
    )
    course = result.scalar_one_or_none()
    
    if not course:
        raise HTTPException(status_code=404, detail="Medication course not found")
    
    adverse_event = AdverseEvent(
        user_id=current_user.id,
        **event_data.dict()
    )
    
    db.add(adverse_event)
    await db.commit()
    await db.refresh(adverse_event)
    
    return adverse_event


@router.get("/antibiotic-summary", response_model=AntibioticSummary)
async def get_antibiotic_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get antibiotic usage summary and alerts"""
    
    now = datetime.utcnow()
    six_months_ago = now - timedelta(days=180)
    twelve_months_ago = now - timedelta(days=365)
    
    # Count antibiotic courses in different periods
    courses_12m = await db.execute(
        select(func.count(MedicationCourse.id)).filter(
            and_(
                MedicationCourse.user_id == current_user.id,
                MedicationCourse.is_antibiotic == True,
                MedicationCourse.start_date >= twelve_months_ago
            )
        )
    )
    courses_12m_count = courses_12m.scalar()
    
    courses_6m = await db.execute(
        select(func.count(MedicationCourse.id)).filter(
            and_(
                MedicationCourse.user_id == current_user.id,
                MedicationCourse.is_antibiotic == True,
                MedicationCourse.start_date >= six_months_ago
            )
        )
    )
    courses_6m_count = courses_6m.scalar()
    
    # Get antibiotic classes used in last 12 months
    classes_result = await db.execute(
        select(MedicationCourse.antibiotic_class).filter(
            and_(
                MedicationCourse.user_id == current_user.id,
                MedicationCourse.is_antibiotic == True,
                MedicationCourse.start_date >= twelve_months_ago,
                MedicationCourse.antibiotic_class.isnot(None)
            )
        ).distinct()
    )
    antibiotic_classes = [row[0] for row in classes_result.fetchall()]
    
    # Get most recent antibiotic course
    recent_result = await db.execute(
        select(MedicationCourse.start_date).filter(
            and_(
                MedicationCourse.user_id == current_user.id,
                MedicationCourse.is_antibiotic == True
            )
        ).order_by(desc(MedicationCourse.start_date)).limit(1)
    )
    most_recent = recent_result.scalar_one_or_none()
    
    # Generate alerts
    alerts = []
    if courses_12m_count > 3:
        alerts.append(f"High antibiotic usage: {courses_12m_count} courses in the last 12 months")
    
    if courses_6m_count > 2:
        alerts.append(f"Recent frequent antibiotic use: {courses_6m_count} courses in the last 6 months")
    
    if len(antibiotic_classes) > 3:
        alerts.append("Multiple antibiotic classes used - discuss with your doctor")
    
    return AntibioticSummary(
        courses_last_12_months=courses_12m_count,
        courses_last_6_months=courses_6m_count,
        antibiotic_classes_used=antibiotic_classes,
        most_recent_course=most_recent,
        overuse_alerts=alerts
    )