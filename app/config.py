import os
from pathlib import Path
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "app" / "data"

# Load local .env if present (safe fallback outside Docker)
env_path = BASE_DIR / ".env"
if env_path.exists():
    try:
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=env_path)
    except Exception:
        pass

class Settings(BaseModel):
    app_name: str = "Jodhpur Nagar Nigam Voice Helpline"
    app_version: str = "1.0.0"
    port: int = int(os.getenv("PORT", "3000"))
    db_path: str = os.getenv("DB_PATH", str(BASE_DIR / "helpline.db"))
    seed_demo: bool = os.getenv("SEED_DEMO", "1").lower() in ("1", "true", "yes")

    # Cloud providers (optional)
    sarvam_api_key: str = os.getenv("SARVAM_API_KEY", "")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    twilio_account_sid: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    twilio_auth_token: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    twilio_phone_number: str = os.getenv("TWILIO_PHONE_NUMBER", "")
    whatsapp_api_token: str = os.getenv("WHATSAPP_API_TOKEN", "")
    whatsapp_phone_number_id: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    dispatch_allowlist: list[str] = [
        num.strip() for num in os.getenv("DISPATCH_ALLOWLIST", "").split(",") if num.strip()
    ]

    # Fast-forward simulation clock offset (in hours)
    simulated_clock_offset_hours: float = 0.0

    @property
    def is_keyless(self) -> bool:
        return not bool(self.sarvam_api_key or self.gemini_api_key or self.twilio_account_sid or self.whatsapp_api_token)

settings = Settings()
