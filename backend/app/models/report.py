"""
Doctor report models
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.database import Base


class DoctorReport(Base):
    __tablename__ = "doctor_reports"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Report metadata
    title = Column(String(255), nullable=False)
    report_type = Column(String(50), default="medication_summary")  # medication_summary, antibiotic_map, adverse_events
    
    # Time range
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    
    # Content
    summary = Column(Text)
    medication_courses_included = Column(Text)  # JSON array of medication_course_ids
    adverse_events_included = Column(Text)  # JSON array of adverse_event_ids
    symptom_logs_included = Column(Text)  # JSON array of symptom_log_ids
    
    # Antibiotic stewardship data
    antibiotic_courses_count = Column(Integer, default=0)
    antibiotic_classes_used = Column(Text)  # JSON array
    overuse_alerts = Column(Text)  # JSON array of alerts
    
    # File generation
    pdf_file_path = Column(String(500))
    pdf_generated = Column(Boolean, default=False)
    
    # QR code sharing
    qr_code_path = Column(String(500))
    sharing_token = Column(String(255))  # Unique token for sharing
    sharing_enabled = Column(Boolean, default=False)
    sharing_expires_at = Column(DateTime)
    
    # Access tracking
    view_count = Column(Integer, default=0)
    last_viewed_at = Column(DateTime)
    
    # Report settings
    include_personal_info = Column(Boolean, default=True)
    include_adverse_events = Column(Boolean, default=True)
    include_adherence_data = Column(Boolean, default=True)
    language = Column(String(10), default="vi")  # vi, en
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    generated_at = Column(DateTime)
    
    # Relationships
    user = relationship("User", back_populates="doctor_reports")
    
    def __repr__(self):
        return f"<DoctorReport(id={self.id}, title={self.title})>"