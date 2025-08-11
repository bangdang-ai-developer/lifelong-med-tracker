"""
Doctor report generation API endpoints
"""
import uuid
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from pydantic import BaseModel

from app.db.database import get_db
from app.models.user import User
from app.models.report import DoctorReport
from app.api.auth import get_current_user
from app.services.report_service import ReportService

router = APIRouter()


class ReportCreate(BaseModel):
    title: str
    report_type: str = "medication_summary"
    start_date: datetime
    end_date: datetime
    include_personal_info: bool = True
    include_adverse_events: bool = True
    include_adherence_data: bool = True
    language: str = "vi"


class ReportResponse(BaseModel):
    id: int
    title: str
    report_type: str
    start_date: datetime
    end_date: datetime
    summary: Optional[str]
    antibiotic_courses_count: int
    antibiotic_classes_used: List[str]
    overuse_alerts: List[str]
    pdf_generated: bool
    sharing_enabled: bool
    sharing_expires_at: Optional[datetime]
    view_count: int
    created_at: datetime
    generated_at: Optional[datetime]


class ReportShareResponse(BaseModel):
    sharing_url: str
    qr_code_url: str
    expires_at: datetime
    sharing_token: str


@router.post("/", response_model=ReportResponse)
async def create_report(
    report_data: ReportCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create new doctor report"""
    
    # Validate date range
    if report_data.start_date >= report_data.end_date:
        raise HTTPException(
            status_code=400,
            detail="End date must be after start date"
        )
    
    # Check if date range is reasonable (max 5 years)
    max_range = timedelta(days=1825)  # 5 years
    if report_data.end_date - report_data.start_date > max_range:
        raise HTTPException(
            status_code=400,
            detail="Date range too large (maximum 5 years)"
        )
    
    # Create report
    report = DoctorReport(
        user_id=current_user.id,
        **report_data.dict(),
        sharing_token=str(uuid.uuid4())
    )
    
    db.add(report)
    await db.commit()
    await db.refresh(report)
    
    # Generate report content asynchronously
    report_service = ReportService(db)
    await report_service.generate_report_content(report.id, current_user.id)
    
    await db.refresh(report)
    return report


@router.get("/", response_model=List[ReportResponse])
async def get_reports(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get user's reports"""
    
    result = await db.execute(
        select(DoctorReport)
        .filter(DoctorReport.user_id == current_user.id)
        .filter(DoctorReport.is_active == True)
        .order_by(DoctorReport.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    reports = result.scalars().all()
    
    return reports


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get specific report"""
    
    result = await db.execute(
        select(DoctorReport).filter(
            and_(
                DoctorReport.id == report_id,
                DoctorReport.user_id == current_user.id,
                DoctorReport.is_active == True
            )
        )
    )
    report = result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    return report


@router.post("/{report_id}/generate-pdf")
async def generate_pdf(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Generate PDF for report"""
    
    result = await db.execute(
        select(DoctorReport).filter(
            and_(
                DoctorReport.id == report_id,
                DoctorReport.user_id == current_user.id
            )
        )
    )
    report = result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    report_service = ReportService(db)
    pdf_path = await report_service.generate_pdf(report.id, current_user.id)
    
    report.pdf_file_path = pdf_path
    report.pdf_generated = True
    await db.commit()
    
    return {"message": "PDF generated successfully", "pdf_path": pdf_path}


@router.post("/{report_id}/share", response_model=ReportShareResponse)
async def enable_sharing(
    report_id: int,
    expires_hours: int = Query(72, ge=1, le=168),  # 1 hour to 1 week
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Enable sharing for report"""
    
    result = await db.execute(
        select(DoctorReport).filter(
            and_(
                DoctorReport.id == report_id,
                DoctorReport.user_id == current_user.id
            )
        )
    )
    report = result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    # Generate new sharing token and expiry
    report.sharing_token = str(uuid.uuid4())
    report.sharing_enabled = True
    report.sharing_expires_at = datetime.utcnow() + timedelta(hours=expires_hours)
    
    await db.commit()
    
    # Generate QR code
    report_service = ReportService(db)
    qr_code_path = await report_service.generate_qr_code(report.id)
    
    report.qr_code_path = qr_code_path
    await db.commit()
    
    base_url = "https://your-domain.com"  # Configure this
    sharing_url = f"{base_url}/shared/{report.sharing_token}"
    qr_code_url = f"{base_url}/qr/{report.sharing_token}"
    
    return ReportShareResponse(
        sharing_url=sharing_url,
        qr_code_url=qr_code_url,
        expires_at=report.sharing_expires_at,
        sharing_token=report.sharing_token
    )


@router.delete("/{report_id}/share")
async def disable_sharing(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Disable sharing for report"""
    
    result = await db.execute(
        select(DoctorReport).filter(
            and_(
                DoctorReport.id == report_id,
                DoctorReport.user_id == current_user.id
            )
        )
    )
    report = result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    report.sharing_enabled = False
    report.sharing_expires_at = None
    await db.commit()
    
    return {"message": "Sharing disabled"}


@router.get("/shared/{sharing_token}")
async def view_shared_report(
    sharing_token: str,
    db: AsyncSession = Depends(get_db)
):
    """View shared report (public endpoint)"""
    
    result = await db.execute(
        select(DoctorReport).filter(
            and_(
                DoctorReport.sharing_token == sharing_token,
                DoctorReport.sharing_enabled == True,
                DoctorReport.sharing_expires_at > datetime.utcnow()
            )
        )
    )
    report = result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(
            status_code=404,
            detail="Shared report not found or expired"
        )
    
    # Increment view count
    report.view_count += 1
    report.last_viewed_at = datetime.utcnow()
    await db.commit()
    
    # Return anonymized report data
    return {
        "title": report.title,
        "report_type": report.report_type,
        "start_date": report.start_date,
        "end_date": report.end_date,
        "summary": report.summary,
        "antibiotic_courses_count": report.antibiotic_courses_count,
        "antibiotic_classes_used": report.antibiotic_classes_used,
        "overuse_alerts": report.overuse_alerts,
        "generated_at": report.generated_at,
        "language": report.language,
        "disclaimer": "This is a shared medical report. Please verify with the patient directly."
    }


@router.delete("/{report_id}")
async def delete_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete report"""
    
    result = await db.execute(
        select(DoctorReport).filter(
            and_(
                DoctorReport.id == report_id,
                DoctorReport.user_id == current_user.id
            )
        )
    )
    report = result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    # Soft delete
    report.is_active = False
    await db.commit()
    
    return {"message": "Report deleted"}