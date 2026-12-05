from passlib.context import CryptContext

SECRET_KEY = "heavy-machinery-secret-key-2026-super-secure"  # ยาวเกิน 32 ตัวอักษรเพื่อแก้คำเตือน HMAC ด้วย
ALGORITHM = "HS256"

# เปลี่ยนจาก bcrypt เป็น pbkdf2_sha256 เพื่อตัดปัญหาเรื่องความยาวรหัสผ่านเกิน 72 bytes
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

