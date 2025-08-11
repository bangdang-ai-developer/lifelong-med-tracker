"""
User model
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

from app.db.database import Base


class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    uuid = Column(String(36), unique=True, index=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255))
    phone = Column(String(20))
    date_of_birth = Column(DateTime)
    
    # Privacy settings
    cloud_sync_enabled = Column(Boolean, default=False)
    data_encryption_enabled = Column(Boolean, default=True)
    
    # Profile
    chronic_conditions = Column(Text)  # JSON string
    allergies = Column(Text)  # JSON string
    emergency_contact = Column(Text)  # Encrypted JSON string
    
    # Account status
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    verification_token = Column(String(255))
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    last_login = Column(DateTime)
    
    # Relationships
    medication_courses = relationship("MedicationCourse", back_populates="user")
    symptom_logs = relationship("SymptomLog", back_populates="user") 
    adverse_events = relationship("AdverseEvent", back_populates="user")
    doctor_reports = relationship("DoctorReport", back_populates="user")
    invoice_scans = relationship("InvoiceScan", back_populates="user")
    
    def __repr__(self):
        return f"<User(email={self.email})>"