# ساخت اولین کاربر مدیر (یک بار اجرا می‌شود)
# اجرا:  python create_admin.py
import getpass

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password

Base.metadata.create_all(engine)
db = SessionLocal()

username = input("نام کاربری مدیر: ").strip()
password = getpass.getpass("رمز عبور (حداقل ۱۰ حرف): ")

if len(password) < 10:
    raise SystemExit("رمز عبور کوتاه است.")
if db.scalar(select(User).where(User.username == username)):
    raise SystemExit("این نام کاربری وجود دارد.")

db.add(User(username=username, password_hash=hash_password(password), role="admin"))
db.commit()
print("مدیر ساخته شد.")
