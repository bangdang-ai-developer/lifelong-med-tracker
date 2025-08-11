"""
Drug information and knowledge base models
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Float
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector

from app.db.database import Base


class Drug(Base):
    __tablename__ = "drugs"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Basic drug information
    brand_name = Column(String(255), nullable=False)
    generic_name = Column(String(255), nullable=False)
    active_substance = Column(String(255), nullable=False)
    
    # Classification
    atc_code = Column(String(20))  # Anatomical Therapeutic Chemical code
    atc_description = Column(String(500))
    therapeutic_class = Column(String(255))
    
    # Antibiotic-specific
    is_antibiotic = Column(Boolean, default=False)
    antibiotic_class = Column(String(100))
    antibiotic_spectrum = Column(String(100))  # narrow, broad
    
    # Physical properties
    strength = Column(String(50))
    dosage_forms = Column(Text)  # JSON array of forms
    routes = Column(Text)  # JSON array of routes
    
    # Regulatory
    registration_number = Column(String(100))
    manufacturer = Column(String(255))
    country_of_origin = Column(String(100))
    
    # Vietnamese market specific
    vietnamese_name = Column(String(255))
    is_otc = Column(Boolean, default=False)  # Over-the-counter
    requires_prescription = Column(Boolean, default=True)
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"<Drug(brand={self.brand_name}, generic={self.generic_name})>"


class DrugKnowledge(Base):
    __tablename__ = "drug_knowledge"
    
    id = Column(Integer, primary_key=True, index=True)
    drug_id = Column(Integer, nullable=True)  # Can be null for general knowledge
    
    # Content
    title = Column(String(500), nullable=False)
    content = Column(Text, nullable=False)
    content_type = Column(String(50), nullable=False)  # indication, contraindication, side_effect, interaction, etc.
    
    # Language
    language = Column(String(10), default="vi")  # vi, en
    
    # Source
    source_type = Column(String(50))  # leaflet, drugbank, literature
    source_reference = Column(String(500))
    confidence_score = Column(Float, default=1.0)
    
    # RAG vector embedding
    embedding = Column(Vector(1536))  # OpenAI ada-002 dimension
    
    # Metadata
    medical_category = Column(String(100))
    target_audience = Column(String(50))  # patient, healthcare_provider, general
    
    # Validation
    is_verified = Column(Boolean, default=False)
    reviewed_by = Column(String(255))
    review_date = Column(DateTime)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"<DrugKnowledge(title={self.title[:50]}, type={self.content_type})>"