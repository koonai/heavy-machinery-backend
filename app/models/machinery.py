import enum
from sqlalchemy import Column, Integer, String, Float, ForeignKey, Enum, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.core.database import Base

class MachineryStatus(str, enum.Enum):
    AVAILABLE = "available"     # ว่างพร้อมรับงาน
    BUSY = "busy"               # กำลังปฏิบัติงาน
    MAINTENANCE = "maintenance" # ซ่อมบำรุง

class Machinery(Base):
    __tablename__ = "machineries"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)            # ชื่อ/รุ่นเครื่องจักร เช่น รถขุด PC200
    category = Column(String(50), nullable=False)         # ประเภท เช่น รถขุด, รถเครน, รถบรรทุก
    license_plate = Column(String(50), nullable=True)     # ทะเบียนรถ / รหัสตัวถัง
    hourly_rate = Column(Float, default=0.0)              # อัตราค่าเช่ารายชั่วโมง
    daily_rate = Column(Float, default=0.0)               # อัตราค่าเช่ารายวัน
    status = Column(Enum(MachineryStatus), default=MachineryStatus.AVAILABLE, nullable=False)
    description = Column(String(255), nullable=True)      # รายละเอียดเพิ่มเติม / สเปค
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # เชื่อมโยงกับบริษัทผู้ให้บริการ (Provider)
    provider_id = Column(Integer, ForeignKey("providers.id"), nullable=False)
    provider = relationship("Provider", back_populates="machineries")
