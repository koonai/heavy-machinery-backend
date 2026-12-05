from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from app.core.database import Base

class IncidentReport(Base):
    __tablename__ = "incident_reports"

    id = Column(Integer, primary_key=True, index=True)
    driver_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    provider_id = Column(Integer, ForeignKey("providers.id"), nullable=False)
    machinery_name = Column(String(150), nullable=True)  # ชื่อหรือทะเบียนรถ/เครื่องจักร
    issue_type = Column(String(100), nullable=False)     # เช่น เครื่องจักรขัดข้อง, อุบัติเหตุหน้างาน
    urgency = Column(String(50), default="normal")       # normal, urgent, critical
    description = Column(Text, nullable=False)
    location = Column(String(255), nullable=True)
    status = Column(String(50), default="pending")       # pending, in_progress, resolved
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
