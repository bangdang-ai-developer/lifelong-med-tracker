"""
Medication-related models
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Float, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.db.database import Base


class AdherenceStatus(enum.Enum):
    TAKEN = "taken"
    MISSED = "missed"
    LATE = "late"
    SKIPPED = "skipped"


class SeverityLevel(enum.Enum):
    MILD = "mild"
    MODERATE = "moderate"
    SEVERE = "severe"


class MedicationCourse(Base):
    __tablename__ = "medication_courses"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Drug information
    drug_name = Column(String(255), nullable=False)
    generic_name = Column(String(255))
    active_substance = Column(String(255))
    atc_code = Column(String(20))  # Anatomical Therapeutic Chemical code
    is_antibiotic = Column(Boolean, default=False)
    antibiotic_class = Column(String(100))
    
    # Dosage information
    strength = Column(String(50))  # e.g., "500mg"
    form = Column(String(50))  # tablet, capsule, liquid, etc.
    route = Column(String(50))  # oral, topical, etc.
    dose_amount = Column(Float)
    dose_unit = Column(String(20))
    frequency_per_day = Column(Integer)
    
    # Course details
    prescribed_days = Column(Integer)
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime)
    actual_end_date = Column(DateTime)
    
    # Prescriber info
    prescriber_name = Column(String(255))
    prescriber_specialty = Column(String(100))
    prescription_number = Column(String(100))
    
    # Source
    source = Column(String(50))  # scan, manual, import
    source_reference = Column(String(255))  # invoice_scan_id, etc.
    
    # Status
    is_completed = Column(Boolean, default=False)
    completion_reason = Column(String(100))  # finished, stopped, side_effects
    
    # Notes
    indication = Column(Text)  # Why it was prescribed
    notes = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="medication_courses")
    dose_events = relationship("DoseEvent", back_populates="medication_course")
    adverse_events = relationship("AdverseEvent", back_populates="medication_course")
    
    def __repr__(self):
        return f"<MedicationCourse(drug={self.drug_name}, user_id={self.user_id})>"


class DoseEvent(Base):
    __tablename__ = "dose_events"
    
    id = Column(Integer, primary_key=True, index=True)
    medication_course_id = Column(Integer, ForeignKey("medication_courses.id"), nullable=False)
    
    # Event details
    scheduled_time = Column(DateTime, nullable=False)
    actual_time = Column(DateTime)
    status = Column(Enum(AdherenceStatus), default=AdherenceStatus.TAKEN)
    
    # Dose information
    dose_taken = Column(Float)  # Actual dose taken
    dose_unit = Column(String(20))
    
    # Context
    taken_with_food = Column(Boolean)
    notes = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    medication_course = relationship("MedicationCourse", back_populates="dose_events")
    
    def __repr__(self):
        return f"<DoseEvent(course_id={self.medication_course_id}, status={self.status})>"


class SymptomLog(Base):
    __tablename__ = "symptom_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    medication_course_id = Column(Integer, ForeignKey("medication_courses.id"), nullable=True)
    
    # Symptom details
    symptom_name = Column(String(255), nullable=False)
    severity = Column(Enum(SeverityLevel), nullable=False)
    description = Column(Text)
    
    # Context
    onset_time = Column(DateTime, nullable=False)
    duration_hours = Column(Integer)
    triggers = Column(Text)  # JSON string
    
    # Relationships to medication
    related_to_medication = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="symptom_logs")
    medication_course = relationship("MedicationCourse")
    
    def __repr__(self):
        return f"<SymptomLog(symptom={self.symptom_name}, severity={self.severity})>"


class AdverseEvent(Base):
    __tablename__ = "adverse_events"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    medication_course_id = Column(Integer, ForeignKey("medication_courses.id"), nullable=False)
    
    # Event details
    event_name = Column(String(255), nullable=False)
    severity = Column(Enum(SeverityLevel), nullable=False)
    description = Column(Text)
    
    # Timing
    onset_time = Column(DateTime, nullable=False)
    resolution_time = Column(DateTime)
    
    # Actions taken
    medication_stopped = Column(Boolean, default=False)
    healthcare_contacted = Column(Boolean, default=False)
    hospitalization_required = Column(Boolean, default=False)
    
    # Classification
    causality_assessment = Column(String(50))  # certain, probable, possible, unlikely
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="adverse_events")
    medication_course = relationship("MedicationCourse", back_populates="adverse_events")
    
    def __repr__(self):
        return f"<AdverseEvent(event={self.event_name}, severity={self.severity})>"