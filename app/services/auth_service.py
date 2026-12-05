from sqlalchemy.orm import Session
# สมมติว่าคุณมี Model User และฟังก์ชันตรวจสอบรหัสผ่าน verify_password
from app.models.user import User  # หรือตำแหน่ง Model User ของคุณ
from app.core.security import verify_password  # ฟังก์ชันเช็ครหัสผ่านที่แฮชไว้

def authenticate_user(db: Session, username: str, password: str):
    # 1. ค้นหาผู้ใช้จากอีเมลหรือชื่อผู้ใช้ในฐานข้อมูล
    user = db.query(User).filter(User.email == username).first()
    
    if not user:
        return False
        
    # 2. ตรวจสอบว่ารหัสผ่านที่กรอกตรงกับรหัสผ่านที่แฮชไว้ในฐานข้อมูลไหม
    if not verify_password(password, user.hashed_password):
        return False
        
    # 3. ถ้าถูกต้องทั้งหมด ให้คืนค่าข้อมูล User กลับไป
    return user