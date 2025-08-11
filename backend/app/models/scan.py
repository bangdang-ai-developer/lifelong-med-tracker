"""
Invoice and prescription scanning models
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Float
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.database import Base


class InvoiceScan(Base):
    __tablename__ = "invoice_scans"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # File information
    original_filename = Column(String(255))
    file_path = Column(String(500))
    file_size_bytes = Column(Integer)
    file_type = Column(String(50))  # image/jpeg, image/png, application/pdf
    
    # Scan metadata
    scan_type = Column(String(50), default="invoice")  # invoice, prescription
    pharmacy_name = Column(String(255))
    pharmacy_address = Column(Text)
    invoice_number = Column(String(100))
    invoice_date = Column(DateTime)
    
    # Processing status
    processing_status = Column(String(50), default="pending")  # pending, processing, completed, failed
    confidence_score = Column(Float)
    
    # AI processing results
    raw_extraction_result = Column(Text)  # JSON string of raw Gemini response
    processing_errors = Column(Text)  # JSON array of errors
    
    # Validation
    user_confirmed = Column(Boolean, default=False)
    items_count = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    processed_at = Column(DateTime)
    
    # Relationships
    user = relationship("User", back_populates="invoice_scans")
    items = relationship("InvoiceItem", back_populates="invoice_scan", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<InvoiceScan(id={self.id}, status={self.processing_status})>"


class InvoiceItem(Base):
    __tablename__ = "invoice_items"
    
    id = Column(Integer, primary_key=True, index=True)
    invoice_scan_id = Column(Integer, ForeignKey("invoice_scans.id"), nullable=False)
    
    # Extracted information
    raw_text = Column(String(500))  # Original text from image
    drug_name = Column(String(255))
    generic_name = Column(String(255))
    active_substance = Column(String(255))
    
    # Dosage information
    strength_value = Column(Float)
    strength_unit = Column(String(20))
    dosage_form = Column(String(50))
    
    # Quantity and instructions
    quantity = Column(Integer)
    dose_amount = Column(Float)
    dose_unit = Column(String(20))
    times_per_day = Column(Integer)
    duration_days = Column(Integer)
    route = Column(String(50))
    
    # Pricing
    unit_price = Column(Float)
    total_price = Column(Float)
    
    # Processing metadata
    confidence_score = Column(Float)
    needs_user_confirmation = Column(Boolean, default=False)
    suggested_matches = Column(Text)  # JSON array of suggested drug matches
    
    # Drug database linkage
    matched_drug_id = Column(Integer)  # Link to drugs table
    is_antibiotic = Column(Boolean, default=False)
    antibiotic_class = Column(String(100))
    atc_code = Column(String(20))
    
    # User actions
    user_confirmed = Column(Boolean, default=False)
    user_corrections = Column(Text)  # JSON object with user corrections
    medication_course_created = Column(Boolean, default=False)
    medication_course_id = Column(Integer)
    
    # Notes
    extraction_notes = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    invoice_scan = relationship("InvoiceScan", back_populates="items")
    
    def __repr__(self):
        return f"<InvoiceItem(drug={self.drug_name}, confidence={self.confidence_score})>"