import logging
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# The placeholder in `.env.example`: anyone can read it, so it can sign anyone's token.
DEFAULT_SECRET_KEY = "change-me-to-a-long-random-string"
MIN_SECRET_KEY_LENGTH = 32

log = logging.getLogger("uvicorn.error")


class Settings(BaseSettings):
    """Application configuration, loaded from environment / .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    PROJECT_NAME: str = "Khojlo API"
    API_V1_PREFIX: str = "/api/v1"
    # "production" refuses to start with an insecure SECRET_KEY and hides /docs.
    ENVIRONMENT: str = "development"

    DATABASE_URL: str = "postgresql+psycopg2://khojlo:khojlo@localhost:5432/khojlo"
    # B14: database connections the API may hold at once (kept open + extra under load).
    # 10 + 30 matches the server's 40 worker threads, so a burst queues briefly instead of
    # every request waiting 30 s and failing. A hosted database caps its connections
    # (Supabase's pooler: see its dashboard): keep the total under that cap.
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 30
    # Seconds a request waits for a free connection before it fails.
    DB_POOL_TIMEOUT: int = 10
    # Log a warning at startup when the database is missing migrations (`alembic upgrade head`).
    SCHEMA_CHECK_ON_STARTUP: bool = True

    SECRET_KEY: str = DEFAULT_SECRET_KEY
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    # ── Login throttling (failed attempts only; a success clears the counter) ──
    # Per (client IP, email): this many wrong passwords lock that pair for the window.
    LOGIN_MAX_FAILURES: int = 5
    # Per client IP across all emails (stops one machine from trying many accounts).
    LOGIN_MAX_FAILURES_PER_IP: int = 30
    LOGIN_FAILURE_WINDOW_SECONDS: int = 900

    BACKEND_CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8080,http://localhost:5000"

    # ── Google Sign-In ──
    # The "Web client" OAuth client ID (client_type 3) from google-services.json.
    # Used as the expected audience when verifying Google ID tokens from the app.
    GOOGLE_WEB_CLIENT_ID: str | None = None

    # ── SMTP / email ──
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str = "no-reply@khojlo.app"
    SMTP_FROM_NAME: str = "Khojlo"
    SMTP_USE_TLS: bool = True

    # ── Email OTP (verification + password reset) ──
    OTP_EXPIRE_MINUTES: int = 10
    OTP_RESEND_COOLDOWN_SECONDS: int = 45
    OTP_MAX_PER_DAY: int = 5
    OTP_MAX_ATTEMPTS: int = 5
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 10

    # ── Search, filtering & comparison (Module 4) ──
    # Businesses are local, so "open now" is evaluated in their timezone, not the server's (UTC).
    BUSINESS_TIMEZONE: str = "Asia/Karachi"
    # A business counts as "new" (badge + ranking tie-break) for this many days after it joins.
    NEW_BUSINESS_DAYS: int = 30
    # Upper bound for the distance filter.
    SEARCH_MAX_RADIUS_KM: float = 50.0

    # ── Reviews (Module 8 R2, BR-28) ──
    # An account must be this old to write a review, and may write this many in 24 hours.
    # 0 switches a limit off, e.g. to show "sign up, then review" in a live demo.
    REVIEW_MIN_ACCOUNT_HOURS: int = 24
    REVIEW_DAILY_LIMIT: int = 5
    # Only an account whose email is verified (or that signed in with Google) may write one.
    REVIEW_NEEDS_VERIFIED_EMAIL: bool = True
    # One account for each mailbox, so "ali+2@gmail.com" can't be a second one.
    ONE_ACCOUNT_PER_MAILBOX: bool = True

    # ── Trust and safety (Module 8 R2, SEC-13) ──
    # Keys the hashes of phone numbers kept after a listing is removed. SECRET_KEY when empty.
    TRUST_HASH_KEY: str | None = None

    # ── Maps & location (Module 6) ──
    # Address lookup provider: "osm" (default, free: Photon search + Nominatim reverse,
    # OpenStreetMap data) or "google" (needs GOOGLE_MAPS_SERVER_KEY).
    GEOCODING_PROVIDER: str = "osm"
    # Nominatim and Photon require an identifying User-Agent; add a contact for production.
    GEOCODING_USER_AGENT: str = "Khojlo/1.0 (local business discovery app)"
    # Public servers by default; point these at self-hosted instances for heavy use.
    PHOTON_URL: str = "https://photon.komoot.io"
    NOMINATIM_URL: str = "https://nominatim.openstreetmap.org"
    # Server-only Google key with just the Geocoding API enabled (GEOCODING_PROVIDER=google).
    GOOGLE_MAPS_SERVER_KEY: str | None = None
    # Keep results in this country (ccTLD) and return text in this language.
    GEOCODING_REGION: str = "pk"
    GEOCODING_LANGUAGE: str = "en"
    # openrouteservice key for the in-app route preview (free plan: account.heigit.org).
    # Without it, the route screen shows the straight-line distance only.
    OPENROUTESERVICE_API_KEY: str | None = None
    OPENROUTESERVICE_URL: str = "https://api.heigit.org/openrouteservice"

    # ── Push notifications: Firebase Cloud Messaging (optional; off when unset) ──
    GOOGLE_APPLICATION_CREDENTIALS: str | None = None
    FIREBASE_PROJECT_ID: str | None = None
    FIREBASE_CLIENT_EMAIL: str | None = None
    FIREBASE_PRIVATE_KEY: str | None = None

    # ── Kai, the AI assistant (Module 7) ──
    # Free providers only for now. Providers are tried in this order; one with no key is
    # skipped, and with none left Kai answers 503 "not set up". Names: groq, groq-fast, openrouter, gemini (Gemini's free tier isn't offered in every region).
    KAI_ENABLED: bool = True
    KAI_PROVIDERS: str = "groq,cerebras,groq-fast,cloudflare,gemini,cohere,openrouter"
    OPENROUTER_API_KEY: str | None = None
    GEMINI_API_KEY: str | None = None
    GROQ_API_KEY: str | None = None
    CEREBRAS_API_KEY: str | None = None
    CLOUDFLARE_API_TOKEN: str | None = None
    CLOUDFLARE_ACCOUNT_ID: str | None = None
    MISTRAL_API_KEY: str | None = None
    COHERE_API_KEY: str | None = None
    DEEPSEEK_API_KEY: str | None = None
    # Model names change often: check each provider's free list before relying on these.
    KAI_OPENROUTER_MODEL: str = "nvidia/nemotron-3.5-super-vl:free"
    KAI_GEMINI_MODEL: str = "gemini-2.5-flash"
    KAI_GROQ_MODEL: str = "openai/gpt-oss-120b"
    KAI_GROQ_FAST_MODEL: str = "openai/gpt-oss-20b"
    KAI_CEREBRAS_MODEL: str = "gpt-oss-120b"
    KAI_CLOUDFLARE_MODEL: str = "@cf/openai/gpt-oss-120b"
    KAI_MISTRAL_MODEL: str = "mistral-small-latest"
    KAI_COHERE_MODEL: str = "command-a-03-2025"
    KAI_DEEPSEEK_MODEL: str = "deepseek-chat"
    KAI_MAX_OUTPUT_TOKENS: int = 700
    KAI_MAX_TOOL_ROUNDS: int = 3
    KAI_TURN_TIMEOUT_SECONDS: float = 20.0
    KAI_HISTORY_TURNS: int = 8
    KAI_MAX_MESSAGE_CHARS: int = 500
    KAI_USER_LIMIT_PER_HOUR: int = 20
    KAI_USER_LIMIT_PER_DAY: int = 60
    # Chats older than this are no longer shown (and are purged later).
    KAI_RETENTION_DAYS: int = 30

    @property
    def kai_provider_names(self) -> list[str]:
        return [n.strip().lower() for n in self.KAI_PROVIDERS.split(",") if n.strip()]

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def insecure_secret_key(self) -> bool:
        return self.SECRET_KEY == DEFAULT_SECRET_KEY or len(self.SECRET_KEY) < MIN_SECRET_KEY_LENGTH

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.BACKEND_CORS_ORIGINS.split(",") if o.strip()]

    @property
    def geocoding_enabled(self) -> bool:
        return self.GEOCODING_PROVIDER != "google" or bool(self.GOOGLE_MAPS_SERVER_KEY)

    @property
    def email_enabled(self) -> bool:
        return bool(self.SMTP_HOST and self.SMTP_USERNAME and self.SMTP_PASSWORD)

    @property
    def firebase_enabled(self) -> bool:
        return bool(
            self.GOOGLE_APPLICATION_CREDENTIALS
            or (self.FIREBASE_PROJECT_ID and self.FIREBASE_CLIENT_EMAIL and self.FIREBASE_PRIVATE_KEY)
        )


def check_secret_key(cfg: Settings) -> None:
    """Refuse to run in production with a guessable signing key; warn loudly elsewhere
    (teammates copy `.env.example`, so development keeps working)."""
    if not cfg.insecure_secret_key:
        return
    if cfg.is_production:
        raise RuntimeError(
            "SECRET_KEY is the placeholder or shorter than "
            f"{MIN_SECRET_KEY_LENGTH} characters. Generate one with: "
            'python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )
    log.warning(
        "SECRET_KEY is the placeholder or too short: anyone can forge login tokens. "
        "Fine for local development; the server refuses to start with ENVIRONMENT=production."
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
