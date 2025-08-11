"""
Report generation service for creating doctor-ready reports
"""
import json
import qrcode
import io
import base64
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func

from app.models.user import User
from app.models.report import DoctorReport
from app.models.medication import MedicationCourse, DoseEvent, SymptomLog, AdverseEvent
from app.core.config import settings


class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def generate_report_content(self, report_id: int, user_id: int) -> None:
        """Generate comprehensive report content"""
        
        # Get report and user data
        report_result = await self.db.execute(
            select(DoctorReport).filter(DoctorReport.id == report_id)
        )
        report = report_result.scalar_one()
        
        user_result = await self.db.execute(
            select(User).filter(User.id == user_id)
        )
        user = user_result.scalar_one()
        
        # Get medication courses in date range
        courses_result = await self.db.execute(
            select(MedicationCourse).filter(
                and_(
                    MedicationCourse.user_id == user_id,
                    MedicationCourse.start_date >= report.start_date,
                    MedicationCourse.start_date <= report.end_date
                )
            ).order_by(MedicationCourse.start_date.desc())
        )
        courses = courses_result.scalars().all()
        
        # Get adverse events in date range
        adverse_events_result = await self.db.execute(
            select(AdverseEvent).filter(
                and_(
                    AdverseEvent.user_id == user_id,
                    AdverseEvent.onset_time >= report.start_date,
                    AdverseEvent.onset_time <= report.end_date
                )
            ).order_by(AdverseEvent.onset_time.desc())
        )
        adverse_events = adverse_events_result.scalars().all()
        
        # Get symptom logs in date range
        symptoms_result = await self.db.execute(
            select(SymptomLog).filter(
                and_(
                    SymptomLog.user_id == user_id,
                    SymptomLog.onset_time >= report.start_date,
                    SymptomLog.onset_time <= report.end_date
                )
            ).order_by(SymptomLog.onset_time.desc())
        )
        symptoms = symptoms_result.scalars().all()
        
        # Generate antibiotic analysis
        antibiotic_analysis = await self._analyze_antibiotic_usage(
            courses, report.start_date, report.end_date
        )
        
        # Generate summary
        summary = await self._generate_summary(
            user, courses, adverse_events, symptoms, antibiotic_analysis, report.language
        )
        
        # Update report with generated content
        report.summary = summary["text"]
        report.medication_courses_included = json.dumps([c.id for c in courses])
        report.adverse_events_included = json.dumps([ae.id for ae in adverse_events])
        report.symptom_logs_included = json.dumps([s.id for s in symptoms])
        report.antibiotic_courses_count = antibiotic_analysis["total_courses"]
        report.antibiotic_classes_used = json.dumps(antibiotic_analysis["classes_used"])
        report.overuse_alerts = json.dumps(antibiotic_analysis["alerts"])
        report.generated_at = datetime.utcnow()
        
        await self.db.commit()
    
    async def _analyze_antibiotic_usage(
        self, 
        courses: List[MedicationCourse], 
        start_date: datetime, 
        end_date: datetime
    ) -> Dict:
        """Analyze antibiotic usage patterns"""
        
        antibiotic_courses = [c for c in courses if c.is_antibiotic]
        
        # Count courses by class
        classes_count = {}
        for course in antibiotic_courses:
            if course.antibiotic_class:
                classes_count[course.antibiotic_class] = classes_count.get(course.antibiotic_class, 0) + 1
        
        # Generate alerts
        alerts = []
        total_courses = len(antibiotic_courses)
        
        # Time-based alerts
        period_days = (end_date - start_date).days
        if period_days <= 180 and total_courses > 2:  # 6 months
            alerts.append("Frequent antibiotic use in short period")
        elif period_days <= 365 and total_courses > 3:  # 12 months
            alerts.append("High antibiotic usage in past year")
        
        # Class diversity alerts
        if len(classes_count) > 3:
            alerts.append("Multiple antibiotic classes used - review with doctor")
        
        # Repeated class usage
        for class_name, count in classes_count.items():
            if count > 2:
                alerts.append(f"Repeated use of {class_name} antibiotics")
        
        # Incomplete courses detection
        incomplete_courses = [c for c in antibiotic_courses if not c.is_completed and c.end_date and c.end_date < datetime.utcnow()]
        if incomplete_courses:
            alerts.append(f"{len(incomplete_courses)} potentially incomplete antibiotic course(s)")
        
        return {
            "total_courses": total_courses,
            "classes_used": list(classes_count.keys()),
            "classes_count": classes_count,
            "alerts": alerts,
            "incomplete_courses": len(incomplete_courses)
        }
    
    async def _generate_summary(
        self,
        user: User,
        courses: List[MedicationCourse],
        adverse_events: List[AdverseEvent],
        symptoms: List[SymptomLog],
        antibiotic_analysis: Dict,
        language: str
    ) -> Dict:
        """Generate report summary"""
        
        if language == "vi":
            return self._generate_summary_vietnamese(user, courses, adverse_events, symptoms, antibiotic_analysis)
        else:
            return self._generate_summary_english(user, courses, adverse_events, symptoms, antibiotic_analysis)
    
    def _generate_summary_vietnamese(self, user, courses, adverse_events, symptoms, antibiotic_analysis) -> Dict:
        """Generate Vietnamese summary"""
        
        summary_parts = []
        
        # Patient info
        summary_parts.append(f"BÁO CÁO THUỐC VÀ SỨC KHỎE - {user.full_name}")
        summary_parts.append(f"Thời gian tạo báo cáo: {datetime.now().strftime('%d/%m/%Y %H:%M')}")
        summary_parts.append("")
        
        # Medication overview
        summary_parts.append("TỔNG QUAN THUỐC:")
        summary_parts.append(f"- Tổng số đợt điều trị: {len(courses)}")
        summary_parts.append(f"- Số đợt dùng kháng sinh: {antibiotic_analysis['total_courses']}")
        
        if courses:
            recent_meds = [c.drug_name for c in courses[:5]]
            summary_parts.append(f"- Thuốc sử dụng gần đây: {', '.join(recent_meds)}")
        
        summary_parts.append("")
        
        # Antibiotic stewardship
        if antibiotic_analysis['total_courses'] > 0:
            summary_parts.append("QUẢN LÝ KHÁNG SINH:")
            summary_parts.append(f"- Các nhóm kháng sinh đã dùng: {', '.join(antibiotic_analysis['classes_used'])}")
            
            if antibiotic_analysis['alerts']:
                summary_parts.append("- Cảnh báo:")
                for alert in antibiotic_analysis['alerts']:
                    summary_parts.append(f"  • {alert}")
            
            summary_parts.append("")
        
        # Adverse events
        if adverse_events:
            summary_parts.append("TÁC DỤNG PHỤ:")
            for ae in adverse_events[:3]:  # Top 3
                summary_parts.append(f"- {ae.event_name} ({ae.severity.value}) - {ae.onset_time.strftime('%d/%m/%Y')}")
            
            if len(adverse_events) > 3:
                summary_parts.append(f"- Và {len(adverse_events) - 3} tác dụng phụ khác...")
            
            summary_parts.append("")
        
        # Symptoms
        if symptoms:
            summary_parts.append("TRIỆU CHỨNG GHI NHẬN:")
            symptom_counts = {}
            for s in symptoms:
                symptom_counts[s.symptom_name] = symptom_counts.get(s.symptom_name, 0) + 1
            
            for symptom, count in list(symptom_counts.items())[:5]:
                summary_parts.append(f"- {symptom}: {count} lần")
            
            summary_parts.append("")
        
        # Recommendations
        summary_parts.append("KHUYẾN NGHỊ:")
        summary_parts.append("- Mang báo cáo này khi khám bác sĩ")
        summary_parts.append("- Thông báo với bác sĩ về tất cả tác dụng phụ")
        summary_parts.append("- Không tự ý thay đổi liều lượng thuốc")
        
        if antibiotic_analysis['alerts']:
            summary_parts.append("- Thảo luận về việc sử dụng kháng sinh với bác sĩ")
        
        return {"text": "\n".join(summary_parts)}
    
    def _generate_summary_english(self, user, courses, adverse_events, symptoms, antibiotic_analysis) -> Dict:
        """Generate English summary"""
        
        summary_parts = []
        
        # Patient info
        summary_parts.append(f"MEDICATION & HEALTH REPORT - {user.full_name}")
        summary_parts.append(f"Generated: {datetime.now().strftime('%m/%d/%Y %H:%M')}")
        summary_parts.append("")
        
        # Medication overview
        summary_parts.append("MEDICATION OVERVIEW:")
        summary_parts.append(f"- Total courses: {len(courses)}")
        summary_parts.append(f"- Antibiotic courses: {antibiotic_analysis['total_courses']}")
        
        if courses:
            recent_meds = [c.drug_name for c in courses[:5]]
            summary_parts.append(f"- Recent medications: {', '.join(recent_meds)}")
        
        summary_parts.append("")
        
        # Antibiotic stewardship
        if antibiotic_analysis['total_courses'] > 0:
            summary_parts.append("ANTIBIOTIC STEWARDSHIP:")
            summary_parts.append(f"- Antibiotic classes used: {', '.join(antibiotic_analysis['classes_used'])}")
            
            if antibiotic_analysis['alerts']:
                summary_parts.append("- Alerts:")
                for alert in antibiotic_analysis['alerts']:
                    summary_parts.append(f"  • {alert}")
            
            summary_parts.append("")
        
        # Adverse events
        if adverse_events:
            summary_parts.append("ADVERSE EVENTS:")
            for ae in adverse_events[:3]:  # Top 3
                summary_parts.append(f"- {ae.event_name} ({ae.severity.value}) - {ae.onset_time.strftime('%m/%d/%Y')}")
            
            if len(adverse_events) > 3:
                summary_parts.append(f"- And {len(adverse_events) - 3} other adverse events...")
            
            summary_parts.append("")
        
        # Symptoms
        if symptoms:
            summary_parts.append("RECORDED SYMPTOMS:")
            symptom_counts = {}
            for s in symptoms:
                symptom_counts[s.symptom_name] = symptom_counts.get(s.symptom_name, 0) + 1
            
            for symptom, count in list(symptom_counts.items())[:5]:
                summary_parts.append(f"- {symptom}: {count} times")
            
            summary_parts.append("")
        
        # Recommendations
        summary_parts.append("RECOMMENDATIONS:")
        summary_parts.append("- Bring this report to medical appointments")
        summary_parts.append("- Inform doctors about all adverse events")
        summary_parts.append("- Do not change medication dosages without consultation")
        
        if antibiotic_analysis['alerts']:
            summary_parts.append("- Discuss antibiotic usage with your doctor")
        
        return {"text": "\n".join(summary_parts)}
    
    async def generate_pdf(self, report_id: int, user_id: int) -> str:
        """Generate PDF report"""
        
        # Get report data
        report_result = await self.db.execute(
            select(DoctorReport).filter(DoctorReport.id == report_id)
        )
        report = report_result.scalar_one()
        
        user_result = await self.db.execute(
            select(User).filter(User.id == user_id)
        )
        user = user_result.scalar_one()
        
        # Create PDF
        pdf_path = f"/tmp/report_{report_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        
        doc = SimpleDocTemplate(pdf_path, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []
        
        # Title
        title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=16, spaceAfter=30)
        story.append(Paragraph(report.title, title_style))
        
        # Patient info
        story.append(Paragraph(f"Patient: {user.full_name}", styles['Normal']))
        story.append(Paragraph(f"Period: {report.start_date.strftime('%Y-%m-%d')} to {report.end_date.strftime('%Y-%m-%d')}", styles['Normal']))
        story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
        story.append(Spacer(1, 20))
        
        # Summary
        if report.summary:
            story.append(Paragraph("Summary", styles['Heading2']))
            summary_lines = report.summary.split('\n')
            for line in summary_lines:
                if line.strip():
                    story.append(Paragraph(line, styles['Normal']))
            story.append(Spacer(1, 20))
        
        # Antibiotic analysis
        if report.antibiotic_courses_count > 0:
            story.append(Paragraph("Antibiotic Analysis", styles['Heading2']))
            story.append(Paragraph(f"Total antibiotic courses: {report.antibiotic_courses_count}", styles['Normal']))
            
            if report.antibiotic_classes_used:
                classes = json.loads(report.antibiotic_classes_used)
                story.append(Paragraph(f"Antibiotic classes: {', '.join(classes)}", styles['Normal']))
            
            if report.overuse_alerts:
                alerts = json.loads(report.overuse_alerts)
                if alerts:
                    story.append(Paragraph("Alerts:", styles['Normal']))
                    for alert in alerts:
                        story.append(Paragraph(f"• {alert}", styles['Normal']))
            
            story.append(Spacer(1, 20))
        
        # Disclaimer
        disclaimer_style = ParagraphStyle('Disclaimer', parent=styles['Normal'], fontSize=10, textColor=colors.grey)
        story.append(Paragraph("Disclaimer: This report is for informational purposes only and should not replace professional medical advice. Always consult with healthcare professionals for medical decisions.", disclaimer_style))
        
        # Build PDF
        doc.build(story)
        
        return pdf_path
    
    async def generate_qr_code(self, report_id: int) -> str:
        """Generate QR code for report sharing"""
        
        report_result = await self.db.execute(
            select(DoctorReport).filter(DoctorReport.id == report_id)
        )
        report = report_result.scalar_one()
        
        # Create QR code with sharing URL
        base_url = "https://your-domain.com"  # Configure this
        sharing_url = f"{base_url}/shared/{report.sharing_token}"
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(sharing_url)
        qr.make(fit=True)
        
        # Create QR code image
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Save as file
        qr_path = f"/tmp/qr_{report.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        img.save(qr_path)
        
        return qr_path