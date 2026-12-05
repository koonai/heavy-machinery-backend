import enum
from sqlalchemy import Column, Integer, String, Enum, ForeignKey, Boolean, DateTime, Float
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime, timezone

from app.core.database import Base

class UserRole(str, enum.Enum):
    CUSTOMER = "customer"
    PROVIDER_ADMIN = "provider_admin"
    DRIVER = "driver"
    PLATFORM_ADMIN = "platform_admin"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False) 
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    phone = Column(String(20), unique=True, nullable=False)
    
    # PIN Authentication (Hashed PIN 6 หลัก)
    pin_code_hash = Column(String(255), nullable=True)
    is_pin_enabled = Column(Boolean, default=False)
    
    role = Column(Enum(UserRole), nullable=False, default=UserRole.CUSTOMER)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    is_available = Column(Boolean, default=True)
    
    # เพิ่มในคลาส User
    last_lat = Column(Float, nullable=True)
    last_lng = Column(Float, nullable=True)
    last_location_updated = Column(DateTime(timezone=True), nullable=True)

    line_user_id = Column(String, nullable=True)

    # Multi-vendor Association (เฉพาะกรณีเป็น Provider หรือ Driver)
    provider_id = Column(Integer, ForeignKey("providers.id"), nullable=True)
    provider = relationship("Provider", back_populates="staff", foreign_keys=[provider_id])



