from datetime import datetime
from time import timezone

from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey
from app.core.database import Base

class Booking(Base):
    __tablename__ = "bookings"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    provider_id = Column(Integer, ForeignKey("providers.id"), nullable=False)
    machinery_id = Column(Integer, ForeignKey("machineries.id"), nullable=False)
    driver_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # รอ Provider มอบหมายคนขับ

    start_date = Column(String(50), nullable=False)      # วันที่เริ่มใช้งาน (เช่น 2026-11-20)
    duration_days = Column(Integer, default=1)           # จำนวนวันที่เช่า
    location = Column(String(255), nullable=False)       # สถานที่หน้างาน
    notes = Column(Text, nullable=True)                  # รายละเอียดงานเพิ่มเติม
    total_price = Column(Float, default=0.0)             # ราคารวมประเมินเบื้องต้น

    # สถานะ: pending (รออนุมัติ), assigned (อนุมัติและจ่ายงานแล้ว), in_progress (กำลังทำงาน), completed (เสร็จสิ้น), cancelled (ยกเลิก)
    status = Column(String(50), default="pending")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
