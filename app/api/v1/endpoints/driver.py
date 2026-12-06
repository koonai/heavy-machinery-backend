from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel

from app.core.database import get_db
from app.core.security import get_password_hash
from app.api.v1.deps import get_current_user
from app.models.user import User, UserRole
from app.models.provider import Provider
from app.schemas.driver import DriverCreate, DriverUpdate, DriverResponse
from app.models.booking import Booking

from typing import Optional
from pydantic import BaseModel
from app.models.incident import IncidentReport
from sqlalchemy import func

class LocationUpdate(BaseModel):
    latitude: float
    longitude: float
    speed: float = 0.0

class IncidentCreate(BaseModel):
    machinery_name: Optional[str] = None
    issue_type: str
    urgency: str = "normal"
    description: str
    location: Optional[str] = None

router = APIRouter(prefix="/drivers", tags=["Drivers"])

def _get_current_provider(current_user: User, db: Session) -> Provider:
    if current_user.role != UserRole.PROVIDER_ADMIN:
        raise HTTPException(status_code=403, detail="เฉพาะ Provider Admin เท่านั้น")
    provider = db.query(Provider).filter(Provider.user_id == current_user.id).first()
    if not provider:
        raise HTTPException(status_code=400, detail="กรุณาตั้งค่าข้อมูลบริษัทก่อนจัดการพนักงานขับรถ")
    return provider

# 1. ดึงรายชื่อพนักงานขับรถทั้งหมดในสังกัดบริษัท
@router.get("/", response_model=List[DriverResponse])
def get_my_drivers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = _get_current_provider(current_user, db)
    return db.query(User).filter(
        User.provider_id == provider.id,
        User.role == UserRole.DRIVER
    ).all()

# 2. สร้างบัญชีพนักงานขับรถใหม่เข้าสังกัดบริษัท
@router.post("/", response_model=DriverResponse)
def create_driver(
    payload: DriverCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = _get_current_provider(current_user, db)

    # ตรวจสอบอีเมลและเบอร์โทรซ้ำในระบบ
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="อีเมลนี้ถูกใช้งานในระบบแล้ว")
    if db.query(User).filter(User.phone == payload.phone).first():
        raise HTTPException(status_code=400, detail="เบอร์โทรศัพท์นี้ถูกใช้งานในระบบแล้ว")

    new_driver = User(
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        hashed_password=get_password_hash(payload.password),
        role=UserRole.DRIVER,
        provider_id=provider.id,
        is_active=True,
        line_user_id=payload.line_user_id.strip() if payload.line_user_id else None
    )
    db.add(new_driver)
    db.commit()
    db.refresh(new_driver)
    return new_driver

# 3. แก้ไขข้อมูลพนักงานขับรถ (หรือเปลี่ยนรหัสผ่าน / ปิดการใช้งาน)
@router.put("/{driver_id}", response_model=DriverResponse)
def update_driver(
    driver_id: int,
    payload: DriverUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = _get_current_provider(current_user, db)
    driver = db.query(User).filter(
        User.id == driver_id,
        User.provider_id == provider.id,
        User.role == UserRole.DRIVER
    ).first()
    if not driver:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูลพนักงานขับรถนี้ในสังกัด")

    if payload.full_name is not None:
        driver.full_name = payload.full_name
    if payload.phone is not None:
        existing_phone = db.query(User).filter(User.phone == payload.phone, User.id != driver.id).first()
        if existing_phone:
            raise HTTPException(status_code=400, detail="เบอร์โทรศัพท์นี้มีผู้ใช้งานอื่นแล้ว")
        driver.phone = payload.phone
    if payload.password is not None and payload.password.strip() != "":
        driver.hashed_password = get_password_hash(payload.password)
    if payload.is_active is not None:
        driver.is_active = payload.is_active
    if payload.line_user_id is not None:
        driver.line_user_id = payload.line_user_id.strip() if payload.line_user_id.strip() != "" else None

    db.commit()
    db.refresh(driver)
    return driver


# 4. ลบพนักงานขับรถออกจากระบบ
@router.delete("/{driver_id}")
def delete_driver(
    driver_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    provider = _get_current_provider(current_user, db)
    driver = db.query(User).filter(
        User.id == driver_id,
        User.provider_id == provider.id,
        User.role == UserRole.DRIVER
    ).first()
    if not driver:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูลพนักงานขับรถนี้")

    db.delete(driver)
    db.commit()
    return {"message": "ลบข้อมูลพนักงานขับรถสำเร็จ"}

class DriverAvailabilityUpdate(BaseModel):
    is_available: bool

def _get_current_driver(current_user: User) -> User:
    if current_user.role != UserRole.DRIVER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="เฉพาะพนักงานขับรถ / ผู้ควบคุมเครื่องจักรเท่านั้น"
        )
    return current_user

# 5. ดึงข้อมูล Dashboard ของคนขับที่ล็อกอินอยู่
@router.get("/me/dashboard")
def get_my_driver_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    driver = _get_current_driver(current_user)
    provider = db.query(Provider).filter(Provider.id == driver.provider_id).first()

    # 1. นับงานที่ได้รับมอบหมายและกำลังปฏิบัติงาน (รองรับทั้งภาษาอังกฤษและภาษาไทย)
    active_jobs = db.query(Booking).filter(
        Booking.driver_id == driver.id,
        func.lower(Booking.status).in_(["assigned", "in_progress", "มอบหมายงาน", "กำลังปฏิบัติงาน"])
    ).all()

    # 2. นับงานที่ปฏิบัติเสร็จสิ้นแล้ว
    completed_jobs_count = db.query(Booking).filter(
        Booking.driver_id == driver.id,
        func.lower(Booking.status).in_(["completed", "เสร็จสิ้น"])
    ).count()

    return {
        "id": driver.id,
        "full_name": driver.full_name,
        "email": driver.email,
        "phone": driver.phone,
        "company_name": provider.company_name if provider else "ไม่ระบุสังกัด",
        "is_available": getattr(driver, "is_available", True),
        "today_jobs": len(active_jobs),
        "completed_jobs": completed_jobs_count,
    }

# 1. ดึงรายการงานทั้งหมดที่ได้รับมอบหมายของ Driver คนนี้
# 1. ดึงรายการงานทั้งหมดที่ได้รับมอบหมายของ Driver คนนี้
@router.get("/me/jobs")
def get_my_driver_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    from app.models.machinery import Machinery  # ป้องกัน import error

    driver = _get_current_driver(current_user)
    jobs = db.query(Booking).filter(
        Booking.driver_id == driver.id
    ).order_by(Booking.id.desc()).all()

    results = []
    for job in jobs:
        machinery = db.query(Machinery).filter(Machinery.id == job.machinery_id).first()
        customer = db.query(User).filter(User.id == job.customer_id).first()
        start_val = getattr(job, "start_date", None)

        results.append({
            "id": job.id,
            "machinery_name": machinery.name if machinery else f"เครื่องจักร #{job.machinery_id}",
            "customer_name": customer.full_name if customer else "ลูกค้า",
            "customer_phone": customer.phone if customer else "-",
            "start_date": str(start_val) if start_val else "-",
            "duration": getattr(job, "duration", 1) or 1,
            "rental_type": getattr(job, "rental_type", "daily") or "daily",
            "site_location": getattr(job, "site_location", None) or getattr(job, "location", "-"),
            "notes": getattr(job, "notes", "-") or "-",
            "total_price": getattr(job, "total_price", None) or getattr(job, "estimated_price", 0) or 0,
            "status": str(job.status) if job.status else "",
        })
    return results

# 2. อัปเดตสถานะงาน (เช่น กดเริ่มปฏิบัติงาน -> in_progress หรือ ส่งงานเสร็จสิ้น -> completed)
@router.put("/me/jobs/{job_id}/status")
def update_my_job_status(
    job_id: int,
    new_status: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    driver = _get_current_driver(current_user)
    job = db.query(Booking).filter(
        Booking.id == job_id,
        Booking.driver_id == driver.id
    ).first()
    if not job:
        raise HTTPException(status_code=404, detail="ไม่พบรายการงานนี้")

    job.status = new_status
    db.commit()
    db.refresh(job)
    return {"message": "อัปเดตสถานะงานสำเร็จ", "status": job.status}

# 6. อัปเดตสถานะความพร้อมปฏิบัติงาน (พร้อมรับงาน / พักปฏิบัติงาน)
@router.patch("/me/availability")
def update_my_availability(
    payload: DriverAvailabilityUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    driver = _get_current_driver(current_user)
    driver.is_available = payload.is_available
    db.commit()
    db.refresh(driver)
    return {
        "status": "success",
        "is_available": driver.is_available,
        "message": "อัปเดตสถานะการปฏิบัติงานเรียบร้อยแล้ว"
    }

# 1. คนขับส่งรายงานแจ้งซ่อม / แจ้งเหตุฉุกเฉิน
@router.post("/me/incidents")
def create_driver_incident(
    payload: IncidentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.DRIVER:
        raise HTTPException(status_code=403, detail="เฉพาะพนักงานขับรถเท่านั้น")
    if not current_user.provider_id:
        raise HTTPException(status_code=400, detail="ไม่พบข้อมูลบริษัทต้นสังกัด")

    new_report = IncidentReport(
        driver_id=current_user.id,
        provider_id=current_user.provider_id,
        machinery_name=payload.machinery_name,
        issue_type=payload.issue_type,
        urgency=payload.urgency,
        description=payload.description,
        location=payload.location,
        status="pending"
    )
    db.add(new_report)
    db.commit()
    db.refresh(new_report)
    return {
        "status": "success",
        "message": "ส่งรายงานแจ้งซ่อม/เหตุฉุกเฉินไปยังผู้ดูแลระบบเรียบร้อยแล้ว",
        "incident_id": new_report.id
    }

# 2. คนขับดูประวัติการแจ้งซ่อมของตนเอง
@router.get("/me/incidents")
def get_my_incidents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.DRIVER:
        raise HTTPException(status_code=403, detail="เฉพาะพนักงานขับรถเท่านั้น")

    reports = db.query(IncidentReport).filter(
        IncidentReport.driver_id == current_user.id
    ).order_by(IncidentReport.created_at.desc()).all()
    return reports

@router.post("/me/location")
def update_driver_location(
    payload: LocationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.DRIVER:
        raise HTTPException(status_code=403, detail="เฉพาะพนักงานขับรถเท่านั้น")

    current_user.last_lat = payload.latitude
    current_user.last_lng = payload.longitude
    current_user.last_location_updated = datetime.now(timezone.utc)
    db.commit()
    return {"status": "ok"}
