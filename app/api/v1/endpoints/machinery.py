from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
from app.api.v1.deps import get_current_user
from app.models.user import User, UserRole
from app.models.provider import Provider
from app.models.machinery import Machinery
from app.schemas.machinery import MachineryCreate, MachineryUpdate, MachineryResponse

router = APIRouter(prefix="/machinery", tags=["Machinery"])

# ฟังก์ชันช่วยเช็กว่า User เป็น Provider และสร้างโปรไฟล์บริษัทแล้วหรือยัง
def _get_current_provider(current_user: User, db: Session) -> Provider:
    if current_user.role != UserRole.PROVIDER_ADMIN:
        raise HTTPException(status_code=403, detail="เฉพาะ Provider Admin เท่านั้น")
    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        raise HTTPException(status_code=400, detail="กรุณาตั้งค่าข้อมูลบริษัทก่อนจัดการเครื่องจักร")
    return provider

# 1. ดึงรายการเครื่องจักรทั้งหมดของบริษัทตัวเอง
@router.get("/", response_model=List[MachineryResponse])
def get_my_machineries(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = _get_current_provider(current_user, db)
    return db.query(Machinery).filter(Machinery.provider_id == provider.id).all()

# 2. เพิ่มเครื่องจักรใหม่
@router.post("/", response_model=MachineryResponse)
def create_machinery(
    payload: MachineryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = _get_current_provider(current_user, db)
    new_machinery = Machinery(
        **payload.model_dump(),
        provider_id=provider.id
    )
    db.add(new_machinery)
    db.commit()
    db.refresh(new_machinery)
    return new_machinery

# 3. แก้ไขข้อมูลเครื่องจักร
@router.put("/{machinery_id}", response_model=MachineryResponse)
def update_machinery(
    machinery_id: int,
    payload: MachineryUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = _get_current_provider(current_user, db)
    machinery = db.query(Machinery).filter(
        Machinery.id == machinery_id,
        Machinery.provider_id == provider.id
    ).first()
    if not machinery:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูลเครื่องจักรนี้")

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(machinery, key, value)

    db.commit()
    db.refresh(machinery)
    return machinery

# 4. ลบเครื่องจักร
@router.delete("/{machinery_id}")
def delete_machinery(
    machinery_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = _get_current_provider(current_user, db)
    machinery = db.query(Machinery).filter(
        Machinery.id == machinery_id,
        Machinery.provider_id == provider.id
    ).first()
    if not machinery:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูลเครื่องจักรนี้")

    db.delete(machinery)
    db.commit()
    return {"message": "ลบข้อมูลเครื่องจักรสำเร็จ"}
