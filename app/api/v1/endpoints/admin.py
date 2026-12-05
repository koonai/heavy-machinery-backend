from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.v1.deps import get_current_user
from app.models.user import User, UserRole
from app.models.provider import Provider
from app.models.machinery import Machinery
from app.models.booking import Booking

router = APIRouter(prefix="/admin", tags=["Platform Admin"])

def _verify_platform_admin(current_user: User):
    if current_user.role != UserRole.PLATFORM_ADMIN:
        raise HTTPException(status_code=403, detail="เฉพาะผู้ดูแลระบบสูงสุด (Platform Admin) เท่านั้น")

# 1. ดึงสถิติภาพรวมทั้งระบบ
@router.get("/overview")
def get_platform_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _verify_platform_admin(current_user)
    return {
        "total_users": db.query(User).count(),
        "total_customers": db.query(User).filter(User.role == UserRole.CUSTOMER).count(),
        "total_drivers": db.query(User).filter(User.role == UserRole.DRIVER).count(),
        "total_providers": db.query(Provider).count(),
        "total_machineries": db.query(Machinery).count(),
        "total_bookings": db.query(Booking).count(),
    }

# 2. ดึงรายชื่อบริษัทผู้ให้บริการทั้งหมด
@router.get("/providers")
def get_all_providers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _verify_platform_admin(current_user)
    providers = db.query(Provider).order_by(Provider.id.desc()).all()
    results = []
    for p in providers:
        owner = db.query(User).filter(User.id == p.user_id).first()
        machinery_count = db.query(Machinery).filter(Machinery.provider_id == p.id).count()
        driver_count = db.query(User).filter(User.provider_id == p.id, User.role == UserRole.DRIVER).count()
        results.append({
            "id": p.id,
            "company_name": p.company_name,
            "tax_id": p.tax_id,
            "phone": p.phone,
            "address": p.address,
            "owner_name": owner.full_name if owner else "-",
            "owner_email": owner.email if owner else "-",
            "is_active": owner.is_active if owner else True,
            "machinery_count": machinery_count,
            "driver_count": driver_count,
        })
    return results

@router.patch("/providers/{provider_id}/approve")
def approve_provider(
    provider_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _verify_platform_admin(current_user)
    provider = db.query(Provider).filter(Provider.id == provider_id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูลผู้ให้บริการ")

    owner = db.query(User).filter(User.id == provider.user_id).first()
    if owner:
        owner.is_active = True
        db.commit()

    return {"message": "อนุมัติผู้ให้บริการเรียบร้อยแล้ว", "is_active": True}

# 3. ดึงรายชื่อผู้ใช้งานทั้งหมด และเปิด/ปิดการใช้งานบัญชี
@router.get("/users")
def get_all_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _verify_platform_admin(current_user)
    users = db.query(User).order_by(User.id.desc()).all()
    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "phone": u.phone,
            "role": u.role.value if hasattr(u.role, "value") else str(u.role),
            "is_active": u.is_active,
        }
        for u in users
    ]

@router.patch("/users/{user_id}/toggle-active")
def toggle_user_active(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _verify_platform_admin(current_user)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="ไม่พบผู้ใช้งาน")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="ไม่สามารถระงับบัญชีตัวเองได้")

    user.is_active = not user.is_active
    db.commit()
    return {"message": "อัปเดตสถานะสำเร็จ", "is_active": user.is_active}

# 4. ดึงรายการจองทั้งหมดในระบบ
@router.get("/bookings")
def get_all_bookings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _verify_platform_admin(current_user)
    bookings = db.query(Booking).order_by(Booking.id.desc()).all()
    results = []
    for b in bookings:
        machinery = db.query(Machinery).filter(Machinery.id == b.machinery_id).first() if getattr(b, "machinery_id", None) else None
        
        provider_id = getattr(b, "provider_id", None) or (machinery.provider_id if machinery else None)
        provider = db.query(Provider).filter(Provider.id == provider_id).first() if provider_id else None
        
        customer = db.query(User).filter(User.id == b.customer_id).first() if getattr(b, "customer_id", None) else None
        driver = db.query(User).filter(User.id == b.driver_id).first() if getattr(b, "driver_id", None) else None

        site_loc = getattr(b, "site_location", None) or getattr(b, "location", None) or getattr(b, "work_location", None) or "-"

        results.append({
            "id": b.id,
            "machinery_name": machinery.name if machinery else f"เครื่องจักร #{getattr(b, 'machinery_id', '-')}",
            "company_name": provider.company_name if provider else "-",
            "customer_name": customer.full_name if customer else "-",
            "driver_name": driver.full_name if driver else "ยังไม่จ่ายงาน",
            "start_date": str(getattr(b, "start_date", "-")),
            "site_location": site_loc,
            "total_price": getattr(b, "total_price", getattr(b, "estimated_price", 0)),
            "status": b.status,
        })
    return results

# 5. ดึงรายการเครื่องจักรทั้งหมดในระบบ
@router.get("/machineries")
def get_all_machineries(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _verify_platform_admin(current_user)
    machineries = db.query(Machinery).order_by(Machinery.id.desc()).all()
    results = []
    for m in machineries:
        provider = db.query(Provider).filter(Provider.id == m.provider_id).first() if getattr(m, "provider_id", None) else None
        results.append({
            "id": m.id,
            "name": m.name,
            "category": getattr(m, "category", "-"),
            "brand": getattr(m, "brand", "-"),
            "model": getattr(m, "model", "-"),
            "license_plate": getattr(m, "license_plate", "-"),
            "daily_rate": getattr(m, "daily_rate", 0),
            "hourly_rate": getattr(m, "hourly_rate", 0),
            "status": getattr(m, "status", "available"),
            "company_name": provider.company_name if provider else "-",
        })
    return results
