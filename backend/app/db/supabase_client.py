from typing import Optional, Dict, Any
from app.core.config import settings

try:
    from supabase import create_client, Client
    SUPABASE_AVAILABLE = True
except ImportError:
    SUPABASE_AVAILABLE = False
    Client = Any  # type: ignore


class SupabaseManager:
    def __init__(self):
        self.client: Optional[Client] = None
        self.admin_client: Optional[Client] = None
        self.is_connected: bool = False
        self._initialize()

    def _initialize(self):
        if not SUPABASE_AVAILABLE:
            return

        url = (settings.SUPABASE_URL or "").strip().rstrip("/")
        if url.endswith("/rest/v1"):
            url = url[: -len("/rest/v1")]

        anon_key = (settings.SUPABASE_KEY or "").strip()
        service_key = (settings.SUPABASE_SERVICE_ROLE_KEY or "").strip()

        if (
            url
            and "your-project" not in url
            and anon_key
            and "your-anon" not in anon_key
        ):
            try:
                self.client = create_client(url, anon_key)
                self.is_connected = True
            except Exception:
                self.client = None
                self.is_connected = False

        if (
            url
            and "your-project" not in url
            and service_key
            and "your-service" not in service_key
        ):
            try:
                self.admin_client = create_client(url, service_key)
            except Exception:
                self.admin_client = None

    def get_user_client(self, access_token: str) -> Optional[Client]:
        """Returns a Supabase client authenticated as the user JWT (enforces RLS)."""
        if not SUPABASE_AVAILABLE or not self.is_connected or not access_token:
            return None
        url = (settings.SUPABASE_URL or "").strip().rstrip("/")
        if url.endswith("/rest/v1"):
            url = url[: -len("/rest/v1")]
        try:
            user_client = create_client(url, (settings.SUPABASE_KEY or "").strip())
            user_client.postgrest.auth(access_token)
            return user_client
        except Exception:
            return None

    def get_status(self) -> Dict[str, Any]:
        return {
            "configured": bool(settings.SUPABASE_URL and "your-project" not in settings.SUPABASE_URL),
            "connected": self.is_connected,
            "admin_connected": bool(self.admin_client),
            "mode": "supabase_cloud" if self.is_connected else "local_mock_fallback"
        }


db_manager = SupabaseManager()
