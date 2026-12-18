# ساخت اولین کاربر مدیر (یک بار اجرا می‌شود)
# اجرا:  python create_admin.py
import getpass

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password

Base.metadata.create_all(engine)
db = SessionLocal()

username = input("name of admin : ").strip()
password = getpass.getpass("password (least 10 char) : ")

if len(password) < 10:
    raise SystemExit("pass is short!")
if db.scalar(select(User).where(User.username == username)):
    raise SystemExit("exist that username")

db.add(User(username=username, password_hash=hash_password(password), role="admin"))
db.commit()
print("admin creat!")
