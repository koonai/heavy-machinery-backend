from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from app.core.database import Base

class Provider(Base):
    __tablename__ = "providers"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String, index=True, nullable=False)
    tax_id = Column(String, unique=True, index=True, nullable=False) # เลขประจำตัวผู้เสียภาษี
    phone = Column(String, nullable=False)
    address = Column(String, nullable=True)
    
    # 1. เชื่อมโยงกับ User ที่เป็นเจ้าของ (Provider Admin) โดยใช้ user_id
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)
    owner = relationship("User", foreign_keys=[user_id])

    # 2. เชื่อมโยงกับพนักงาน/คนขับในสังกัด โดยใช้ provider_id จากตาราง users
    staff = relationship("User", back_populates="provider", foreign_keys="User.provider_id")
    # 3. เชื่อมโยงกับเครื่องจักรในสังกัด
    machineries = relationship("Machinery", back_populates="provider", cascade="all, delete-orphan")
