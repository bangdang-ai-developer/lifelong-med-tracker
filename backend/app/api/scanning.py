"""
Invoice and prescription scanning API endpoints
"""
import os
import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from pydantic import BaseModel, Field

from app.db.database import get_db
from app.models.user import User
from app.models.scan import InvoiceScan, InvoiceItem
from app.api.auth import get_current_user
from app.services.gemini_service import GeminiService
from app.services.drug_service import DrugService
from app.core.config import settings

router = APIRouter()


class InvoiceItemResponse(BaseModel):
    id: int
    raw_text: str
    drug_name: str
    generic_name: Optional[str]
    strength_value: Optional[float]
    strength_unit: Optional[str]
    dosage_form: Optional[str]
    quantity: Optional[int]
    dose_amount: Optional[float]
    dose_unit: Optional[str]
    times_per_day: Optional[int]
    duration_days: Optional[int]
    route: Optional[str]
    unit_price: Optional[float]
    total_price: Optional[float]
    confidence_score: Optional[float]
    needs_user_confirmation: bool
    suggested_matches: Optional[List[dict]]
    is_antibiotic: bool
    antibiotic_class: Optional[str]
    user_confirmed: bool
    medication_course_created: bool


class InvoiceScanResponse(BaseModel):
    id: int
    original_filename: str
    scan_type: str
    pharmacy_name: Optional[str]
    pharmacy_address: Optional[str]
    invoice_number: Optional[str]
    processing_status: str
    confidence_score: Optional[float]
    user_confirmed: bool
    items_count: int
    items: Optional[List[InvoiceItemResponse]]
    created_at: str


class ScanParseResponse(BaseModel):
    scan_id: int
    items: List[dict]
    warnings: List[str]
    confidence_avg: float
    disclaimer: str


class ItemConfirmation(BaseModel):
    item_id: int
    confirmed_data: dict
    create_medication_course: bool = True


@router.post("/parse", response_model=ScanParseResponse)
async def parse_invoice_scan(
    file: UploadFile = File(...),
    scan_type: str = "invoice",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Parse invoice/prescription image using Google Gemini Vision"""
    
    # Validate file type and size
    allowed_types = ["image/jpeg", "image/png", "image/webp", "application/pdf"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Please upload JPEG, PNG, WebP, or PDF."
        )
    
    file_size_mb = len(await file.read()) / (1024 * 1024)
    await file.seek(0)  # Reset file position
    
    if file_size_mb > settings.MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size is {settings.MAX_FILE_SIZE_MB}MB."
        )
    
    try:
        # Save file temporarily
        file_content = await file.read()
        temp_path = f"/tmp/{current_user.uuid}_{file.filename}"
        
        with open(temp_path, "wb") as f:
            f.write(file_content)
        
        # Create scan record
        scan = InvoiceScan(
            user_id=current_user.id,
            original_filename=file.filename,
            file_path=temp_path,
            file_size_bytes=len(file_content),
            file_type=file.content_type,
            scan_type=scan_type,
            processing_status="processing"
        )
        
        db.add(scan)
        await db.commit()
        await db.refresh(scan)
        
        # Process with Gemini Vision
        gemini_service = GeminiService()
        extraction_result = await gemini_service.extract_medication_info(temp_path)
        
        # Parse and validate results
        items_data = extraction_result.get("items", [])
        warnings = extraction_result.get("warnings", [])
        confidence_scores = [item.get("confidence", 0.0) for item in items_data]
        confidence_avg = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0
        
        # Store raw extraction result
        scan.raw_extraction_result = json.dumps(extraction_result)
        scan.confidence_score = confidence_avg
        scan.processing_status = "completed"
        scan.processed_at = datetime.utcnow()
        scan.items_count = len(items_data)
        
        # Create invoice items with drug matching
        drug_service = DrugService(db)
        processed_items = []
        
        for item_data in items_data:
            # Match with drug database
            drug_matches = await drug_service.find_drug_matches(
                drug_name=item_data.get("drug_name", ""),
                active_substance=item_data.get("substance", "")
            )
            
            needs_confirmation = (
                item_data.get("confidence", 0) < 0.8 or 
                not drug_matches or 
                len(drug_matches) > 1
            )
            
            best_match = drug_matches[0] if drug_matches else None
            
            invoice_item = InvoiceItem(
                invoice_scan_id=scan.id,
                raw_text=item_data.get("raw", ""),
                drug_name=item_data.get("drug_name", ""),
                generic_name=item_data.get("substance", ""),
                active_substance=item_data.get("substance", ""),
                strength_value=item_data.get("strength_value"),
                strength_unit=item_data.get("strength_unit"),
                dosage_form=item_data.get("form"),
                quantity=item_data.get("quantity"),
                dose_amount=item_data.get("dose_amount"),
                dose_unit=item_data.get("dose_unit"),
                times_per_day=item_data.get("times_per_day"),
                duration_days=item_data.get("days"),
                route=item_data.get("route"),
                confidence_score=item_data.get("confidence", 0.0),
                needs_user_confirmation=needs_confirmation,
                suggested_matches=json.dumps([{
                    "id": match.id,
                    "brand_name": match.brand_name,
                    "generic_name": match.generic_name,
                    "is_antibiotic": match.is_antibiotic,
                    "antibiotic_class": match.antibiotic_class
                } for match in drug_matches[:3]]),
                matched_drug_id=best_match.id if best_match else None,
                is_antibiotic=best_match.is_antibiotic if best_match else False,
                antibiotic_class=best_match.antibiotic_class if best_match else None,
                atc_code=best_match.atc_code if best_match else None
            )
            
            db.add(invoice_item)
            processed_items.append(item_data)
        
        await db.commit()
        
        # Clean up temporary file
        if os.path.exists(temp_path):
            os.remove(temp_path)
        
        disclaimer = (
            "This information is extracted from your image and may contain errors. "
            "Please review carefully before confirming. Always consult healthcare "
            "professionals for medical advice."
        )
        
        return ScanParseResponse(
            scan_id=scan.id,
            items=processed_items,
            warnings=warnings,
            confidence_avg=confidence_avg,
            disclaimer=disclaimer
        )
        
    except Exception as e:
        # Clean up on error
        if 'temp_path' in locals() and os.path.exists(temp_path):
            os.remove(temp_path)
        
        # Update scan status
        if 'scan' in locals():
            scan.processing_status = "failed"
            scan.processing_errors = json.dumps([str(e)])
            await db.commit()
        
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")


@router.post("/confirm")
async def confirm_scan_items(
    scan_id: int,
    confirmations: List[ItemConfirmation],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Confirm and create medication courses from scan items"""
    
    # Verify scan belongs to user
    result = await db.execute(
        select(InvoiceScan).filter(
            and_(
                InvoiceScan.id == scan_id,
                InvoiceScan.user_id == current_user.id
            )
        )
    )
    scan = result.scalar_one_or_none()
    
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    
    from app.models.medication import MedicationCourse
    from datetime import datetime, timedelta
    
    created_courses = []
    
    for confirmation in confirmations:
        # Get invoice item
        item_result = await db.execute(
            select(InvoiceItem).filter(
                and_(
                    InvoiceItem.id == confirmation.item_id,
                    InvoiceItem.invoice_scan_id == scan_id
                )
            )
        )
        item = item_result.scalar_one_or_none()
        
        if not item:
            continue
        
        # Update item with user corrections
        confirmed_data = confirmation.confirmed_data
        item.drug_name = confirmed_data.get("drug_name", item.drug_name)
        item.generic_name = confirmed_data.get("generic_name", item.generic_name)
        item.strength_value = confirmed_data.get("strength_value", item.strength_value)
        item.strength_unit = confirmed_data.get("strength_unit", item.strength_unit)
        item.dose_amount = confirmed_data.get("dose_amount", item.dose_amount)
        item.times_per_day = confirmed_data.get("times_per_day", item.times_per_day)
        item.duration_days = confirmed_data.get("duration_days", item.duration_days)
        item.user_confirmed = True
        item.user_corrections = json.dumps(confirmed_data)
        
        # Create medication course if requested
        if confirmation.create_medication_course and not item.medication_course_created:
            start_date = datetime.utcnow()
            end_date = None
            
            if item.duration_days:
                end_date = start_date + timedelta(days=item.duration_days)
            
            course = MedicationCourse(
                user_id=current_user.id,
                drug_name=item.drug_name,
                generic_name=item.generic_name,
                active_substance=item.active_substance,
                atc_code=item.atc_code,
                is_antibiotic=item.is_antibiotic,
                antibiotic_class=item.antibiotic_class,
                strength=f"{item.strength_value}{item.strength_unit}" if item.strength_value and item.strength_unit else None,
                form=item.dosage_form,
                route=item.route,
                dose_amount=item.dose_amount,
                dose_unit=item.dose_unit,
                frequency_per_day=item.times_per_day,
                prescribed_days=item.duration_days,
                start_date=start_date,
                end_date=end_date,
                source="scan",
                source_reference=str(scan.id)
            )
            
            db.add(course)
            await db.commit()
            await db.refresh(course)
            
            item.medication_course_created = True
            item.medication_course_id = course.id
            created_courses.append(course.id)
    
    # Mark scan as user confirmed
    scan.user_confirmed = True
    await db.commit()
    
    return {
        "message": f"Confirmed {len(confirmations)} items",
        "created_courses": created_courses
    }


@router.get("/history", response_model=List[InvoiceScanResponse])
async def get_scan_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get user's scan history"""
    
    result = await db.execute(
        select(InvoiceScan)
        .filter(InvoiceScan.user_id == current_user.id)
        .order_by(InvoiceScan.created_at.desc())
    )
    scans = result.scalars().all()
    
    return scans


@router.get("/{scan_id}", response_model=InvoiceScanResponse)
async def get_scan_details(
    scan_id: int,
    include_items: bool = True,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get scan details with items"""
    
    query = select(InvoiceScan).filter(
        and_(
            InvoiceScan.id == scan_id,
            InvoiceScan.user_id == current_user.id
        )
    )
    
    if include_items:
        query = query.options(selectinload(InvoiceScan.items))
    
    result = await db.execute(query)
    scan = result.scalar_one_or_none()
    
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    
    return scan