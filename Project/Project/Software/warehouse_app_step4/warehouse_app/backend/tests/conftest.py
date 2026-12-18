# تنظیمات مشترک آزمون‌ها: پیش از import برنامه، پایگاه داده و پوشه‌ی عکس موقت می‌گذاریم
import os
import tempfile

os.environ.setdefault("SECRET_KEY", "test-secret-key-test-secret-key-1234567890")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("UPLOADS_DIR", os.path.join(tempfile.mkdtemp(), "uploads"))
