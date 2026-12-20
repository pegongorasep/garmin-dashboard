"""Configuración por variables de entorno. Nada de secretos en el repo."""
import os
from dataclasses import dataclass, field
from pathlib import Path

WEB = Path(__file__).parent


def _local(url: str) -> bool:
    return url.startswith(("http://localhost", "http://127.0.0.1"))


@dataclass
class Settings:
    database_url: str = ""
    secret_key: str = ""
    base_url: str = "http://localhost:8000"
    resend_api_key: str = ""
    correo_de: str = "Ahí la Llevas <entrar@ahilallevas.com>"
    oidc_audience: str = ""
    exigir_reglas: bool = True   # terms of use gate (web/reglas_uso.py); tests turn it off in the shared fixture
    admin_correo: str = ""
    # URL de las llaves públicas de GitHub Actions (se cambia solo en pruebas)
    jwks_url: str = "https://token.actions.githubusercontent.com/.well-known/jwks"
    plantilla_repo: str = "garmin-dashboard-template"   # PLANTILLA_REPO; cambiar a PLANTILLA_V5_REPO cuando exista el repo definitivo
    nombre_repo_sugerido: str = "ahilallevas-datos"   # nombre que se propone para la copia de cada persona
    google_client_id: str = ""       # GOOGLE_CLIENT_ID; vacío = sin botón de Google
    google_client_secret: str = ""
    apple_services_id: str = ""      # APPLE_SERVICES_ID (e.g. com.ahilallevas.web); empty = no Sign in with Apple on the web
    anthropic_api_key: str = ""      # ANTHROPIC_API_KEY; vacío = sin Haiku (la hoja de InBody se escribe a mano)
    github_app_id: str = ""          # GITHUB_APP_*; vacíos = sin GitHub App (guía vieja)
    github_app_slug: str = ""
    github_app_client_id: str = ""
    github_app_client_secret: str = ""
    github_app_private_key: str = ""
    fotos_bucket: str = ""           # FOTOS_BUCKET: bucket privado de las fotos del chat; vacío = carpeta local
    fotos_dir: str = ""              # FOTOS_DIR: carpeta local (vacío = web/fotos_dev/)
    fcm_proyecto: str = ""           # FCM_PROYECTO: proyecto de Firebase para el push nativo; vacío = sin FCM
    apns_key: str = ""               # APNS_KEY: contents of the Apple .p8 key (PEM); any of the three APNS_* empty = no APNs push
    apns_key_id: str = ""            # APNS_KEY_ID
    apns_team_id: str = ""           # APNS_TEAM_ID
    revisor_correo: str = ""         # REVISOR_CORREO: the store reviewers' account (a `.test` address; web/demo_mundo.py); empty = no demo world
    revisor_codigo_hash: str = ""    # REVISOR_CODIGO_HASH: sha256 hex of the fixed sign-in code of that account; empty = the code is disabled
    ios_app_store_id: str = "6849675279"   # IOS_APP_STORE_ID: numeric App Store id for the update link (public); empty = TestFlight
    extra: dict = field(default_factory=dict)

    @property
    def apns_activo(self) -> bool:
        return bool(self.apns_key and self.apns_key_id and self.apns_team_id)

    def __post_init__(self):
        if not self.database_url:
            self.database_url = f"sqlite:///{WEB / 'dev.db'}"
        if self.database_url.startswith("postgres://"):
            self.database_url = "postgresql+psycopg://" + self.database_url[len("postgres://"):]
        elif self.database_url.startswith("postgresql://"):
            self.database_url = "postgresql+psycopg://" + self.database_url[len("postgresql://"):]
        self.base_url = self.base_url.rstrip("/")
        if not self.secret_key:
            if not _local(self.base_url):
                raise RuntimeError("Falta SECRET_KEY (obligatoria fuera de localhost)")
            self.secret_key = "solo-para-desarrollo-local"
        self.oidc_audience = self.oidc_audience or self.base_url

    @property
    def app_github(self) -> bool:
        """True si están los cinco datos de la GitHub App."""
        return all((self.github_app_id, self.github_app_slug, self.github_app_client_id,
                    self.github_app_client_secret, self.github_app_private_key))

    @property
    def cookie_segura(self) -> bool:
        """Cookies `Secure` siempre, salvo en localhost sobre http (desarrollo)."""
        return not _local(self.base_url)


# Plantilla definitiva de v5 (carpeta plantilla_v5/); aún no se crea en GitHub
PLANTILLA_V5_REPO = "ahi-la-llevas-plantilla"
PLANTILLA_V5_URL = f"https://github.com/pegongorasep/{PLANTILLA_V5_REPO}"


def desde_entorno() -> Settings:
    # Los secretos pegados en Secret Manager suelen traer un salto de línea al final
    e = {k: v.strip() for k, v in os.environ.items()}
    return Settings(database_url=e.get("DATABASE_URL", ""), secret_key=e.get("SECRET_KEY", ""),
                    base_url=e.get("BASE_URL", "http://localhost:8000"), resend_api_key=e.get("RESEND_API_KEY", ""),
                    correo_de=e.get("CORREO_DE", "Ahí la Llevas <entrar@ahilallevas.com>"),
                    oidc_audience=e.get("OIDC_AUDIENCE", ""), plantilla_repo=e.get("PLANTILLA_REPO", "garmin-dashboard-template"), admin_correo=e.get("ADMIN_CORREO", ""),
                    google_client_id=e.get("GOOGLE_CLIENT_ID", ""), google_client_secret=e.get("GOOGLE_CLIENT_SECRET", ""),
                    apple_services_id=e.get("APPLE_SERVICES_ID", ""),
                    anthropic_api_key=e.get("ANTHROPIC_API_KEY", ""),
                    github_app_id=e.get("GITHUB_APP_ID", ""), github_app_slug=e.get("GITHUB_APP_SLUG", ""),
                    github_app_client_id=e.get("GITHUB_APP_CLIENT_ID", ""),
                    github_app_client_secret=e.get("GITHUB_APP_CLIENT_SECRET", ""),
                    github_app_private_key=e.get("GITHUB_APP_PRIVATE_KEY", "").replace("\\n", "\n"),
                    fotos_bucket=e.get("FOTOS_BUCKET", ""), fotos_dir=e.get("FOTOS_DIR", ""),
                    fcm_proyecto=e.get("FCM_PROYECTO", ""), ios_app_store_id=e.get("IOS_APP_STORE_ID", "6849675279"),
                    apns_key=e.get("APNS_KEY", "").replace("\\n", "\n"), apns_key_id=e.get("APNS_KEY_ID", ""), apns_team_id=e.get("APNS_TEAM_ID", ""),
                    revisor_correo=e.get("REVISOR_CORREO", "").lower(),
                    revisor_codigo_hash=e.get("REVISOR_CODIGO_HASH", "").lower())
