"""Runtime settings, read once from environment variables (prefix TALENTPATH_)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    """All server settings, read once from TALENTPATH_* and provider environment variables: environment, database,
    sign-in tokens, AI keys, code runner, event bus, email and links.
    """
    env: str = field(default_factory=lambda: os.getenv("TALENTPATH_ENV", "development"))
    database_url: str = field(
        default_factory=lambda: os.getenv("TALENTPATH_DATABASE_URL", "sqlite:///./talentpath.db")
    )
    jwt_secret: str = field(default_factory=lambda: os.getenv("TALENTPATH_JWT_SECRET", "dev-only-secret-change-me-before-any-deployment"))
    jwt_minutes: int = field(default_factory=lambda: int(os.getenv("TALENTPATH_JWT_MINUTES", "720")))
    # AI provider: "fake" (deterministic, no key needed) or "live" (Groq, then Grok, then Gemini;
    # each used only when its API key is set). Any value other than "fake" means live.
    llm_provider: str = field(default_factory=lambda: os.getenv("TALENTPATH_LLM", "fake"))
    xai_api_key: str = field(default_factory=lambda: os.getenv("XAI_API_KEY", ""))
    xai_model: str = field(default_factory=lambda: os.getenv("XAI_MODEL", "grok-4"))
    xai_base_url: str = field(default_factory=lambda: os.getenv("XAI_BASE_URL", "https://api.x.ai/v1"))
    groq_api_key: str = field(default_factory=lambda: os.getenv("GROQ_API_KEY", ""))
    # a second Groq key: the tutor's backup, and the first choice for long content generation (curriculum, lessons,
    # viva questions), so writing content never uses up the tutor key's rate limit
    groq_api_key_2: str = field(default_factory=lambda: os.getenv("GROQ_API_KEY_2", ""))
    groq_model: str = field(default_factory=lambda: os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"))
    groq_base_url: str = field(default_factory=lambda: os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"))
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))
    # Code execution: "local" (development only) or "judge0"
    code_runner: str = field(default_factory=lambda: os.getenv("TALENTPATH_CODE_RUNNER", "local"))
    judge0_url: str = field(default_factory=lambda: os.getenv("JUDGE0_URL", "http://judge0:2358"))
    # Event bus: "memory" (in-process, deterministic) or "redis"
    event_bus: str = field(default_factory=lambda: os.getenv("TALENTPATH_EVENT_BUS", "memory"))
    redis_url: str = field(default_factory=lambda: os.getenv("REDIS_URL", "redis://redis:6379/0"))
    whisper_url: str = field(default_factory=lambda: os.getenv("WHISPER_URL", ""))
    # Embeddings for RAG: a Text Embeddings Inference server running BAAI/bge-m3 (production);
    # empty = deterministic hashing embedder (development and tests)
    embeddings_url: str = field(default_factory=lambda: os.getenv("EMBEDDINGS_URL", ""))
    # xAPI Learning Record Store (C23). Empty URL = statements stay in the Evidence table only.
    lrs_url: str = field(default_factory=lambda: os.getenv("LRS_URL", ""))
    lrs_api_key: str = field(default_factory=lambda: os.getenv("LRS_API_KEY", ""))
    lrs_api_secret: str = field(default_factory=lambda: os.getenv("LRS_API_SECRET", ""))
    # Service token for the MCP endpoint (C20). Empty = the /mcp endpoint refuses tool calls.
    mcp_token: str = field(default_factory=lambda: os.getenv("TALENTPATH_MCP_TOKEN", ""))
    # Browser origins allowed to call the API directly, comma-separated (for example the Netlify site).
    cors_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        o.strip().rstrip("/") for o in os.getenv("TALENTPATH_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if o.strip()))
    # Create the synthetic demo accounts (known password) at start-up. Switch off on a public deployment.
    seed_demo: bool = field(default_factory=lambda: os.getenv("TALENTPATH_SEED_DEMO", "true").lower() in ("1", "true", "yes"))
    # Judge0 authentication token (Judge0's AUTHN_TOKEN), sent as X-Auth-Token. Empty = no header.
    judge0_auth_token: str = field(default_factory=lambda: os.getenv("JUDGE0_AUTH_TOKEN", ""))

    # Anyone may self-register as a student or associate. Off on a real deployment: access comes by invite.
    open_signup: bool = field(default_factory=lambda: os.getenv("TALENTPATH_OPEN_SIGNUP", "true").lower() in ("1", "true", "yes"))
    # Address of the web app, used in invite and password reset links.
    public_url: str = field(default_factory=lambda: os.getenv("TALENTPATH_PUBLIC_URL", "http://localhost:5173").rstrip("/"))
    # Email: an SMTP server (for example Gmail with an app password) or Resend (https://resend.com).
    # Neither configured = no email; invite and reset links are shown to the person who made them instead.
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.getenv("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.getenv("SMTP_PASSWORD", "").replace(" ", ""))
    resend_api_key: str = field(default_factory=lambda: os.getenv("RESEND_API_KEY", ""))
    mail_from: str = field(default_factory=lambda: os.getenv("TALENTPATH_MAIL_FROM", ""))
    invite_days: int = field(default_factory=lambda: int(os.getenv("TALENTPATH_INVITE_DAYS", "7")))
    reset_minutes: int = field(default_factory=lambda: int(os.getenv("TALENTPATH_RESET_MINUTES", "60")))

    @property
    def smtp_enabled(self) -> bool:
        """True when SMTP email is fully configured (host, user and password)."""
        return bool(self.smtp_host and self.smtp_user and self.smtp_password)

    @property
    def email_enabled(self) -> bool:
        """True when email can be sent, by SMTP or by Resend."""
        return self.smtp_enabled or bool(self.resend_api_key and self.mail_from)

    @property
    def is_production(self) -> bool:
        """True when running as the production server."""
        return self.env == "production"


settings = Settings()
