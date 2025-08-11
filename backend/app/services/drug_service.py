"""
Drug database service for matching and searching
"""
from typing import List, Optional, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from fuzzywuzzy import fuzz

from app.models.drug import Drug


class DrugService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def find_drug_matches(
        self,
        drug_name: str,
        active_substance: Optional[str] = None,
        strength: Optional[str] = None,
        limit: int = 5
    ) -> List[Drug]:
        """Find matching drugs using fuzzy matching"""
        
        if not drug_name:
            return []
        
        # First, try exact matches
        exact_query = select(Drug).filter(
            or_(
                func.lower(Drug.brand_name) == drug_name.lower(),
                func.lower(Drug.generic_name) == drug_name.lower(),
                func.lower(Drug.vietnamese_name) == drug_name.lower()
            ),
            Drug.is_active == True
        )
        
        if strength:
            exact_query = exact_query.filter(Drug.strength.ilike(f"%{strength}%"))
        
        result = await self.db.execute(exact_query.limit(limit))
        exact_matches = result.scalars().all()
        
        if exact_matches:
            return exact_matches
        
        # If no exact matches, try fuzzy matching
        all_drugs_query = select(Drug).filter(Drug.is_active == True)
        result = await self.db.execute(all_drugs_query)
        all_drugs = result.scalars().all()
        
        # Calculate fuzzy match scores
        scored_matches = []
        
        for drug in all_drugs:
            scores = []
            
            # Compare with brand name
            if drug.brand_name:
                scores.append(fuzz.ratio(drug_name.lower(), drug.brand_name.lower()))
            
            # Compare with generic name
            if drug.generic_name:
                scores.append(fuzz.ratio(drug_name.lower(), drug.generic_name.lower()))
            
            # Compare with Vietnamese name
            if drug.vietnamese_name:
                scores.append(fuzz.ratio(drug_name.lower(), drug.vietnamese_name.lower()))
            
            # Compare with active substance if provided
            if active_substance and drug.active_substance:
                scores.append(fuzz.ratio(active_substance.lower(), drug.active_substance.lower()))
            
            # Get the best score
            best_score = max(scores) if scores else 0
            
            # Bonus points for strength match
            if strength and drug.strength and strength.lower() in drug.strength.lower():
                best_score += 10
            
            if best_score >= 60:  # Threshold for fuzzy matches
                scored_matches.append((drug, best_score))
        
        # Sort by score and return top matches
        scored_matches.sort(key=lambda x: x[1], reverse=True)
        return [match[0] for match in scored_matches[:limit]]
    
    async def get_antibiotic_classes(self) -> List[str]:
        """Get all antibiotic classes in the database"""
        
        result = await self.db.execute(
            select(Drug.antibiotic_class)
            .filter(
                Drug.is_antibiotic == True,
                Drug.antibiotic_class.isnot(None),
                Drug.is_active == True
            )
            .distinct()
        )
        
        classes = [row[0] for row in result.fetchall()]
        return sorted(classes)
    
    async def get_atc_codes(self, level: int = 1) -> List[Dict]:
        """Get ATC codes by level (1-5)"""
        
        result = await self.db.execute(
            select(Drug.atc_code, func.count(Drug.id).label('count'))
            .filter(
                Drug.atc_code.isnot(None),
                Drug.is_active == True
            )
            .group_by(Drug.atc_code)
            .order_by(func.count(Drug.id).desc())
        )
        
        atc_data = []
        for atc_code, count in result.fetchall():
            if len(atc_code) >= level:
                code_level = atc_code[:level]
                atc_data.append({
                    "code": code_level,
                    "full_code": atc_code,
                    "count": count,
                    "description": self._get_atc_description(code_level)
                })
        
        return atc_data
    
    def _get_atc_description(self, atc_code: str) -> str:
        """Get ATC code description"""
        
        # Basic ATC level 1 descriptions
        level1_descriptions = {
            "A": "Alimentary tract and metabolism",
            "B": "Blood and blood forming organs",
            "C": "Cardiovascular system",
            "D": "Dermatologicals",
            "G": "Genito urinary system and sex hormones",
            "H": "Systemic hormonal preparations",
            "J": "Antiinfectives for systemic use",
            "L": "Antineoplastic and immunomodulating agents",
            "M": "Musculo-skeletal system",
            "N": "Nervous system",
            "P": "Antiparasitic products",
            "R": "Respiratory system",
            "S": "Sensory organs",
            "V": "Various"
        }
        
        if len(atc_code) >= 1:
            return level1_descriptions.get(atc_code[0], "Unknown")
        
        return "Unknown"
    
    async def normalize_drug_name(self, drug_name: str) -> Dict:
        """Normalize drug name to standard format"""
        
        matches = await self.find_drug_matches(drug_name, limit=1)
        
        if not matches:
            return {
                "original": drug_name,
                "normalized": None,
                "found": False,
                "suggestions": []
            }
        
        best_match = matches[0]
        
        # Get similar drugs as suggestions
        suggestions = await self.find_drug_matches(drug_name, limit=5)
        
        return {
            "original": drug_name,
            "normalized": {
                "id": best_match.id,
                "brand_name": best_match.brand_name,
                "generic_name": best_match.generic_name,
                "active_substance": best_match.active_substance,
                "atc_code": best_match.atc_code,
                "is_antibiotic": best_match.is_antibiotic,
                "antibiotic_class": best_match.antibiotic_class
            },
            "found": True,
            "suggestions": [
                {
                    "id": drug.id,
                    "brand_name": drug.brand_name,
                    "generic_name": drug.generic_name
                }
                for drug in suggestions
            ]
        }