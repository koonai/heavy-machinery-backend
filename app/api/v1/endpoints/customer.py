from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.v1.deps import get_current_user
from app.models.user import User, UserRole
from app.models.provider import Provider
from app.models.machinery import Machinery
from app.models.booking import Booking

router = APIRouter(prefix="/customer", tags=["Customer"])

class BookingCreate(BaseModel):
    machinery_id: int
    start_date: str
    duration_days: int = 1
    location: str
    notes: Optional[str] = None

# 1. ดึงรายการเครื่องจักรทั้งหมดที่พร้อมให้บริการ (แสดงชื่อบริษัทเจ้าของรถด้วย)
@router.get("/machineries")
def get_available_machineries(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    results = (
        db.query(Machinery, Provider.company_name)
        .join(Provider, Machinery.provider_id == Provider.id)
        .all()
    )

    machinery_list = []
    for m, company_name in results:
        machinery_type = getattr(m, "category", None) or getattr(m, "type", "") or ""
        machinery_list.append({
            "id": m.id,
            "name": getattr(m, "name", "เครื่องจักรหนัก"),
            "type": machinery_type,
            "category": machinery_type,
            "brand": getattr(m, "brand", ""),
            "model": getattr(m, "model", ""),
            "daily_rate": getattr(m, "daily_rate", getattr(m, "price_per_day", 0)),
            "status": getattr(m, "status", "available"),
            "provider_id": m.provider_id,
            "company_name": company_name,
        })

    return machinery_list

# 2. ลูกค้ากดส่งคำขอจองเครื่องจักร
@router.post("/bookings")
def create_booking(
    payload: BookingCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.CUSTOMER:
        raise HTTPException(status_code=403, detail="เฉพาะบัญชีลูกค้า (Customer) เท่านั้น")

    machinery = db.query(Machinery).filter(Machinery.id == payload.machinery_id).first()
    if not machinery:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูลเครื่องจักรที่เลือก")

    rate = getattr(machinery, "daily_rate", getattr(machinery, "price_per_day", 0)) or 0
    total_price = float(rate) * payload.duration_days

    new_booking = Booking(
        customer_id=current_user.id,
        provider_id=machinery.provider_id,
        machinery_id=machinery.id,
        start_date=payload.start_date,
        duration_days=payload.duration_days,
        location=payload.location,
        notes=payload.notes,
        total_price=total_price,
        status="pending"
    )
    db.add(new_booking)
    db.commit()
    db.refresh(new_booking)

    return {
        "status": "success",
        "message": "ส่งคำขอจองเครื่องจักรเรียบร้อยแล้ว รอผู้ให้บริการยืนยัน",
        "booking_id": new_booking.id
    }

# 3. ลูกค้าดูรายการจองทั้งหมดของตนเอง
@router.get("/bookings")
def get_my_bookings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.CUSTOMER:
        raise HTTPException(status_code=403, detail="เฉพาะบัญชีลูกค้าเท่านั้น")

    records = (
        db.query(Booking, Machinery, Provider.company_name)
        .join(Machinery, Booking.machinery_id == Machinery.id)
        .join(Provider, Booking.provider_id == Provider.id)
        .filter(Booking.customer_id == current_user.id)
        .order_by(Booking.created_at.desc())
        .all()
    )

    return [
        {
            "id": b.id,
            "machinery_name": getattr(m, "name", "เครื่องจักร"),
            "company_name": company_name,
            "start_date": b.start_date,
            "duration_days": b.duration_days,
            "location": b.location,
            "total_price": b.total_price,
            "status": b.status,
        }
        for b, m, company_name in records
    ]

# 4. ลูกค้ากดยกเลิกคำขอจอง (ยกเลิกได้เฉพาะรายการที่ยังรออนุมัติ)
@router.patch("/bookings/{booking_id}/cancel")
def cancel_my_booking(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.CUSTOMER:
        raise HTTPException(status_code=403, detail="เฉพาะบัญชีลูกค้าเท่านั้น")

    booking = (
        db.query(Booking)
        .filter(
            Booking.id == booking_id,
            Booking.customer_id == current_user.id
        )
        .first()
    )
    if not booking:
        raise HTTPException(status_code=404, detail="ไม่พบรายการจองนี้")

    current_status = str(booking.status or "").lower().strip()
    if current_status not in ["pending", "รออนุมัติ", "รอผู้ให้บริการอนุมัติ"]:
        raise HTTPException(
            status_code=400,
            detail="ไม่สามารถยกเลิกได้ เนื่องจากผู้ให้บริการอนุมัติหรือดำเนินการแล้ว"
        )

    booking.status = "cancelled"
    db.commit()
    db.refresh(booking)

    return {
        "status": "success",
        "message": "ยกเลิกรายการจองเรียบร้อยแล้ว",
        "booking_id": booking.id
    }
