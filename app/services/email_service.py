import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# ตั้งค่าข้อมูล SMTP (แนะนำให้ใช้ Environment Variables ในการใช้งานจริง)
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "your_email@gmail.com"
SENDER_PASSWORD = "your_app_password" # รหัสผ่านสำหรับแอป (App Password ของ Gmail)

def send_reset_password_email(to_email: str, reset_token: str):
    # สร้างลิงก์ที่จะส่งไปในเมล (ชี้มาที่หน้าเว็บ Reset Password ของเรา)
    reset_link = f"http://localhost:3000/reset-password?token={reset_token}"

    subject = "คำขอรีเซ็ตรหัสผ่าน - Heavy Machinery Portal"
    body = f"""
    สวัสดีครับ,
    
    คุณได้รับอีเมลฉบับนี้เนื่องจากมีคำขอรีเซ็ตรหัสผ่านสำหรับบัญชีของคุณ
    กรุณาคลิกลิงก์ด้านล่างเพื่อตั้งรหัสผ่านใหม่ (ลิงก์นี้มีอายุการใช้งาน 15 นาที):
    
    {reset_link}
    
    หากคุณไม่ได้เป็นผู้ขอรีเซ็ตรหัสผ่าน สามารถละเว้นอีเมลฉบับนี้ได้
    
    ขอแสดงความนับถือ,
    Heavy Machinery Portal Team
    """

    message = MIMEMultipart()
    message["From"] = SENDER_EMAIL
    message["To"] = to_email
    message["Subject"] = subject

    message.attach(MIMEText(body, "plain"))

    try:
        # เชื่อมต่อกับ SMTP Server และส่งเมล
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls() # เข้ารหัสความปลอดภัย
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, to_email, message.as_string())
        print(f"ส่งอีเมลรีเซ็ตไปที่ {to_email} สำเร็จ!")
        return True
    except Exception as e:
        print(f"เกิดข้อผิดพลาดในการส่งอีเมล: {e}")
        return False