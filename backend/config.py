from dataclasses import dataclass
import os
from functools import lru_cache
from dotenv import load_dotenv


load_dotenv()


def normalize_psycopg_url(database_url: str) -> str:
    cleaned = database_url.strip()
    if cleaned.startswith("postgresql+psycopg://"):
        return "postgresql://" + cleaned[len("postgresql+psycopg://"):]
    if cleaned.startswith("postgres://"):
        return "postgresql://" + cleaned[len("postgres://"):]
    return cleaned


def normalize_sqlalchemy_url(database_url: str) -> str:
    cleaned = database_url.strip()
    if cleaned.startswith("postgresql+psycopg://"):
        return cleaned
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://"):]
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://"):]
    return cleaned


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    google_api_key: str
    google_chat_model: str
    google_embedding_model: str
    openai_api_key: str
    openai_chat_model: str
    openai_embedding_model: str
    database_url: str
    pgvector_collection: str
    supabase_url: str
    supabase_anon_key: str
    spotipy_client_id: str
    spotipy_client_secret: str
    spotipy_redirect_uri: str
    spotify_refresh_token: str
    cors_origins: tuple[str, ...]

    @property
    def psycopg_database_url(self) -> str:
        return normalize_psycopg_url(self.database_url)

    @property
    def sqlalchemy_database_url(self) -> str:
        return normalize_sqlalchemy_url(self.database_url)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    raw_cors = os.getenv("CORS_ORIGINS", "http://localhost:3000")
    origins = tuple(item.strip().rstrip("/") for item in raw_cors.split(",") if item.strip())

    google_key = (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY", "")).strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    explicit_provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    if explicit_provider in {"google", "openai"}:
        provider = explicit_provider
    elif google_key:
        provider = "google"
    else:
        provider = "openai"

    return Settings(
        llm_provider=provider,
        google_api_key=google_key,
        google_chat_model=os.getenv("GOOGLE_CHAT_MODEL", "gemini-3.5-flash-lite").strip(),
        google_embedding_model=os.getenv("GOOGLE_EMBEDDING_MODEL", "gemini-embedding-001").strip(),
        openai_api_key=openai_key,
        openai_chat_model=os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini").strip(),
        openai_embedding_model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small").strip(),
        database_url=os.getenv("DATABASE_URL", "").strip(),
        pgvector_collection=os.getenv("PGVECTOR_COLLECTION", "moodify_knowledge").strip(),
        supabase_url=os.getenv("SUPABASE_URL", "").strip().rstrip("/"),
        supabase_anon_key=os.getenv("SUPABASE_ANON_KEY", "").strip(),
        spotipy_client_id=(
            os.getenv("SPOTIPY_CLIENT_ID") or os.getenv("SPOTIFY_CLIENT_ID", "")
        ).strip(),
        spotipy_client_secret=(
            os.getenv("SPOTIPY_CLIENT_SECRET") or os.getenv("SPOTIFY_CLIENT_SECRET", "")
        ).strip(),
        spotipy_redirect_uri=(
            os.getenv("SPOTIPY_REDIRECT_URI")
            or os.getenv("SPOTIFY_REDIRECT_URI")
            or "http://127.0.0.1:8888/callback"
        ).strip(),
        spotify_refresh_token=os.getenv("SPOTIFY_REFRESH_TOKEN", "").strip(),
        cors_origins=origins or ("http://localhost:3000",),
    )
