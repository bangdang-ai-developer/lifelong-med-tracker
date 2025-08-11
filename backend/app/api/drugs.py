"""
Drug database API endpoints
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, func
from pydantic import BaseModel

from app.db.database import get_db
from app.models.user import User
from app.models.drug import Drug
from app.api.auth import get_current_user

router = APIRouter()


class DrugResponse(BaseModel):
    id: int
    brand_name: str
    generic_name: str
    active_substance: str
    atc_code: Optional[str]
    therapeutic_class: Optional[str]
    is_antibiotic: bool
    antibiotic_class: Optional[str]
    strength: Optional[str]
    dosage_forms: Optional[List[str]]
    routes: Optional[List[str]]
    vietnamese_name: Optional[str]
    is_otc: bool
    requires_prescription: bool


class DrugSearchResponse(BaseModel):
    drugs: List[DrugResponse]
    total_count: int
    page: int
    limit: int


@router.get("/search", response_model=DrugSearchResponse)
async def search_drugs(
    q: str = Query(..., min_length=2, description="Search query"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, le=100),
    is_antibiotic: Optional[bool] = None,
    atc_code: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Search drugs in database"""
    
    # Build search query
    search_term = f"%{q.lower()}%"
    
    query = select(Drug).filter(
        or_(
            func.lower(Drug.brand_name).like(search_term),
            func.lower(Drug.generic_name).like(search_term),
            func.lower(Drug.active_substance).like(search_term),
            func.lower(Drug.vietnamese_name).like(search_term)
        )
    ).filter(Drug.is_active == True)
    
    # Apply filters
    if is_antibiotic is not None:
        query = query.filter(Drug.is_antibiotic == is_antibiotic)
    
    if atc_code:
        query = query.filter(Drug.atc_code.like(f"{atc_code}%"))
    
    # Get total count
    count_result = await db.execute(
        select(func.count(Drug.id)).select_from(query.subquery())
    )
    total_count = count_result.scalar()
    
    # Apply pagination and execute
    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)
    
    result = await db.execute(query)
    drugs = result.scalars().all()
    
    return DrugSearchResponse(
        drugs=drugs,
        total_count=total_count,
        page=page,
        limit=limit
    )


@router.get("/{drug_id}", response_model=DrugResponse)
async def get_drug(
    drug_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get specific drug information"""
    
    result = await db.execute(
        select(Drug).filter(
            Drug.id == drug_id,
            Drug.is_active == True
        )
    )
    drug = result.scalar_one_or_none()
    
    if not drug:
        raise HTTPException(status_code=404, detail="Drug not found")
    
    return drug


@router.post("/resolve")
async def resolve_drug_name(
    drug_name: str,
    strength: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Resolve drug name to get standardized information"""
    
    from app.services.drug_service import DrugService
    
    drug_service = DrugService(db)
    matches = await drug_service.find_drug_matches(
        drug_name=drug_name,
        strength=strength
    )
    
    if not matches:
        return {
            "resolved": False,
            "message": "No matching drugs found",
            "suggestions": []
        }
    
    best_match = matches[0]
    suggestions = matches[:5]  # Top 5 matches
    
    return {
        "resolved": True,
        "best_match": {
            "id": best_match.id,
            "brand_name": best_match.brand_name,
            "generic_name": best_match.generic_name,
            "active_substance": best_match.active_substance,
            "is_antibiotic": best_match.is_antibiotic,
            "antibiotic_class": best_match.antibiotic_class,
            "atc_code": best_match.atc_code
        },
        "suggestions": [
            {
                "id": drug.id,
                "brand_name": drug.brand_name,
                "generic_name": drug.generic_name,
                "confidence": 0.95 if drug == best_match else 0.8
            }
            for drug in suggestions
        ]
    }