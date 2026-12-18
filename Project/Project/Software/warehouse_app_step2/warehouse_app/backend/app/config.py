# تنظیمات برنامه؛ مقدارها از فایل .env خوانده می‌شوند (نه از داخل کد)
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    secret_key: str                                   # کلید امضای توکن (اجباری)
    database_url: str = "sqlite:///./warehouse.db"    # برای نسخه‌ی نهایی: آدرس PostgreSQL
    access_token_minutes: int = 15                    # عمر توکن
    frontend_origin: str = "http://localhost:5173"    # فقط همین آدرس اجازه‌ی CORS دارد
    max_failed_logins: int = 5                        # بعد از این تعداد رمز اشتباه، حساب قفل می‌شود
    lock_minutes: int = 5                             # مدت قفل
    uploads_dir: str = "uploads"                      # پوشه‌ی عکس‌های تشخیص (روی دیسک، نه در پایگاه داده)
    max_image_bytes: int = 2_000_000                  # حداکثر حجم هر عکس (۲ مگابایت)
    device_online_seconds: int = 60                   # اگر آخرین ارتباط دستگاه قدیمی‌تر از این باشد، آفلاین است

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()

if len(settings.secret_key) < 32 or settings.secret_key == "CHANGE_ME":
    raise RuntimeError("SECRET_KEY در فایل .env باید یک رشته‌ی تصادفی حداقل ۳۲ حرفی باشد.")
