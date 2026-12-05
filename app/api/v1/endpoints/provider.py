from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, aliased
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.api.v1.deps import get_current_user
from app.models.user import User, UserRole

from app.schemas.provider import ProviderCreate, ProviderResponse

from app.models.provider import Provider
from app.models.machinery import Machinery
from app.models.incident import IncidentReport
from app.models.booking import Booking
from app.services.line_service import send_line_push_message

router = APIRouter(prefix="/provider", tags=["Provider"])

class IncidentStatusUpdate(BaseModel):
    status: str  # pending, in_progress, resolved

class ProviderUpdate(BaseModel):
    company_name: Optional[str] = None
    tax_id: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None

class BookingAssignRequest(BaseModel):
    driver_id: Optional[int] = None
    status: str
    
# 1. สร้างข้อมูลบริษัทผู้ให้บริการ (ผูกกับ User ที่ล็อกอินอยู่)
@router.post("/profile", response_model=ProviderResponse)
def create_provider_profile(
    payload: ProviderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.PROVIDER_ADMIN:
        raise HTTPException(status_code=403, detail="เฉพาะ Provider Admin เท่านั้น")

    # เช็กว่า User นี้เคยสร้างโปรไฟล์บริษัทไปแล้วหรือยัง
    existing_user_provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if existing_user_provider:
        raise HTTPException(status_code=400, detail="บัญชีนี้ได้สร้างข้อมูลบริษัทไว้แล้ว")

    # เช็กเลขผู้เสียภาษีซ้ำ
    existing_tax = db.query(Provider).filter(Provider.tax_id == payload.tax_id).first()
    if existing_tax:
        raise HTTPException(status_code=400, detail="เลขประจำตัวผู้เสียภาษีนี้ถูกลงทะเบียนแล้ว")
    
    new_provider = Provider(
        company_name=payload.company_name,
        tax_id=payload.tax_id,
        phone=payload.phone,
        address=payload.address,
        user_id=current_user.id
    )
    db.add(new_provider)
    db.commit()
    db.refresh(new_provider)

    # อัปเดต provider_id กลับไปที่ตาราง users ด้วยเพื่อให้รู้ว่าอยู่สังกัดบริษัทนี้
    current_user.provider_id = new_provider.id
    db.commit()

    return new_provider

# 2. ดึงข้อมูลบริษัทของ User ที่กำลังล็อกอินอยู่
@router.get("/profile", response_model=ProviderResponse)
def get_my_provider_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="ยังไม่ได้ตั้งค่าข้อมูลบริษัท")
    return provider

# 3. แก้ไขข้อมูลบริษัท
@router.put("/profile", response_model=ProviderResponse)
def update_my_provider_profile(
    payload: ProviderUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูลบริษัท")

    if payload.company_name is not None:
        provider.company_name = payload.company_name
    if payload.tax_id is not None:
        provider.tax_id = payload.tax_id
    if payload.phone is not None:
        provider.phone = payload.phone
    if payload.address is not None:
        provider.address = payload.address

    db.commit()
    db.refresh(provider)
    return provider

# 4. ดึงตัวเลขสรุปสำหรับหน้า Provider Dashboard
@router.get("/dashboard-stats")
def get_provider_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
                                                 
    if not provider:
        return {
            "has_profile": False,
            "provider_id": 0,
            "company_name": "ยังไม่ได้ตั้งค่าข้อมูลบริษัท",
            "machinery_count": 0,
            "driver_count": 0,
            "quotation_count": 0,
            "active_jobs_count": 0,
            "pending_incidents_count": 0
        }

    machinery_count = db.query(Machinery).filter(Machinery.provider_id == provider.id).count()
    driver_count = db.query(User).filter(
        User.provider_id == provider.id,
        User.role == UserRole.DRIVER
    ).count()
    pending_incidents_count = db.query(IncidentReport).filter(
        IncidentReport.provider_id == provider.id,
        IncidentReport.status != "resolved"
    ).count()

    # นับใบจองใหม่ที่รออนุมัติ (status == 'pending')
    quotation_count = db.query(Booking).filter(
        Booking.provider_id == provider.id,
        Booking.status == "pending"
    ).count()

    # นับงานที่อนุมัติแล้วและกำลังปฏิบัติงาน
    active_jobs_count = db.query(Booking).filter(
        Booking.provider_id == provider.id,
        Booking.status.in_(["assigned", "in_progress"])
    ).count()

    return {
        "has_profile": True,
        "provider_id": provider.id,
        "company_name": provider.company_name,
        "machinery_count": machinery_count,
        "driver_count": driver_count,
        "quotation_count": quotation_count,
        "active_jobs_count": active_jobs_count,
        "pending_incidents_count": pending_incidents_count
    }

# 5. ดึงรายการใบจองทั้งหมดของบริษัท
@router.get("/bookings")
def get_provider_bookings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.PROVIDER_ADMIN:
        raise HTTPException(status_code=403, detail="เฉพาะ Provider Admin เท่านั้น")

    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        return []

    CustomerUser = aliased(User)
    DriverUser = aliased(User)

    results = (
        db.query(
            Booking,
            Machinery.name.label("machinery_name"),
            CustomerUser.full_name.label("customer_name"),
            CustomerUser.phone.label("customer_phone"),
            DriverUser.full_name.label("driver_name"),
        )
        .join(Machinery, Booking.machinery_id == Machinery.id)
        .join(CustomerUser, Booking.customer_id == CustomerUser.id)
        .outerjoin(DriverUser, Booking.driver_id == DriverUser.id)
        .filter(Booking.provider_id == provider.id)
        .order_by(Booking.created_at.desc())
        .all()
    )

    return [
        {
            "id": r.Booking.id,
            "machinery_name": r.machinery_name,
            "customer_name": r.customer_name,
            "customer_phone": r.customer_phone,
            "driver_id": r.Booking.driver_id,
            "driver_name": r.driver_name,
            "start_date": r.Booking.start_date,
            "duration_days": r.Booking.duration_days,
            "location": r.Booking.location,
            "notes": r.Booking.notes,
            "total_price": r.Booking.total_price,
            "status": r.Booking.status,
            # เปลี่ยนจาก r.Booking.created_at.isoformat() เป็นแบบนี้ครับ:
            "created_at": r.Booking.created_at.isoformat() if r.Booking.created_at else None,

        }
        for r in results
    ]

# 6. ดึงรายชื่อคนขับของบริษัท (สำหรับใส่ใน Dropdown ตอนมอบหมายงาน)
@router.get("/drivers")
def get_provider_drivers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        return []

    drivers = db.query(User).filter(
        User.provider_id == provider.id,
        User.role == UserRole.DRIVER
    ).all()

    return [{"id": d.id, "full_name": d.full_name, "phone": d.phone} for d in drivers]

# 7. อนุมัติใบจองพร้อมมอบหมายคนขับ หรือเปลี่ยนสถานะงาน
@router.patch("/bookings/{booking_id}")
def update_provider_booking(
    booking_id: int,
    payload: BookingAssignRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.PROVIDER_ADMIN:
        raise HTTPException(status_code=403, detail="เฉพาะ Provider Admin เท่านั้น")

    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    booking = db.query(Booking).filter(
        Booking.id == booking_id,
        Booking.provider_id == provider.id
    ).first()

    if not booking:
        raise HTTPException(status_code=404, detail="ไม่พบรายการจองนี้")

    if payload.driver_id is not None:
        booking.driver_id = payload.driver_id
    booking.status = payload.status

    db.commit()

    # ส่งแจ้งเตือนผ่าน LINE เมื่อมอบหมายงานให้คนขับ (assigned)
    if payload.status == "assigned" and booking.driver_id:
        driver = db.query(User).filter(User.id == booking.driver_id).first()
        print("=== DEBUG LINE ===")
        print("Driver ID:", booking.driver_id)
        print("Driver Name:", driver.full_name if driver else "None")
        print("LINE User ID in DB:", getattr(driver, "line_user_id", "NO_COLUMN"))
        print("==================")

        machinery = db.query(Machinery).filter(Machinery.id == booking.machinery_id).first()
        customer = db.query(User).filter(User.id == booking.customer_id).first()

        if driver and getattr(driver, "line_user_id", None):
            msg = (
                f"🚜 แจ้งเตือนงานใหม่ #{booking.id}\n"
                f"บริษัท: {provider.company_name}\n"
                f"เครื่องจักร: {machinery.name if machinery else '-'}\n"
                f"ลูกค้า: {customer.full_name if customer else '-'} ({customer.phone if customer else '-'})\n"
                f"เริ่มงาน: {booking.start_date} ({booking.duration_days} วัน)\n"
                f"หน้างาน: {booking.location}\n"
                f"กรุณาเข้าสู่ระบบ Driver Center เพื่อกดเริ่มปฏิบัติงานครับ"
            )
            send_line_push_message(driver.line_user_id, msg)

    return {"status": "success", "message": "อัปเดตสถานะใบจองเรียบร้อยแล้ว"}


# 1. ดึงรายการแจ้งซ่อม/เหตุฉุกเฉินทั้งหมดของบริษัท
@router.get("/incidents")
def get_provider_incidents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.PROVIDER_ADMIN:
        raise HTTPException(status_code=403, detail="เฉพาะ Provider Admin เท่านั้น")

    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        return []

    reports = (
        db.query(IncidentReport, User.full_name)
        .join(User, IncidentReport.driver_id == User.id)
        .filter(IncidentReport.provider_id == provider.id)
        .order_by(IncidentReport.created_at.desc())
        .all()
    )

    return [
        {
            "id": r.IncidentReport.id,
            "driver_name": r.full_name,
            "machinery_name": r.IncidentReport.machinery_name,
            "issue_type": r.IncidentReport.issue_type,
            "urgency": r.IncidentReport.urgency,
            "description": r.IncidentReport.description,
            "location": r.IncidentReport.location,
            "status": r.IncidentReport.status,
            "created_at": r.IncidentReport.created_at.isoformat(),
        }
        for r in reports
    ]

# 2. อัปเดตสถานะการซ่อม
@router.patch("/incidents/{incident_id}")
def update_incident_status(
    incident_id: int,
    payload: IncidentStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.PROVIDER_ADMIN:
        raise HTTPException(status_code=403, detail="เฉพาะ Provider Admin เท่านั้น")

    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    report = db.query(IncidentReport).filter(
        IncidentReport.id == incident_id,
        IncidentReport.provider_id == provider.id
    ).first()

    if not report:
        raise HTTPException(status_code=404, detail="ไม่พบรายการแจ้งซ่อมนี้")

    report.status = payload.status
    db.commit()
    return {"status": "success", "message": "อัปเดตสถานะการซ่อมเรียบร้อยแล้ว"}

@router.get("/drivers/locations")
def get_drivers_live_locations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.PROVIDER_ADMIN:
        raise HTTPException(status_code=403, detail="เฉพาะ Provider Admin เท่านั้น")

    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        return []

    drivers = db.query(User).filter(
        User.provider_id == provider.id,
        User.role == UserRole.DRIVER
    ).all()

    return [
        {
            "id": d.id,
            "full_name": d.full_name,
            "phone": d.phone,
            "is_available": getattr(d, "is_available", True),
            "latitude": getattr(d, "last_lat", None),
            "longitude": getattr(d, "last_lng", None),
            "updated_at": d.last_location_updated.isoformat() if getattr(d, "last_location_updated", None) else None
        }
        for d in drivers
    ]
