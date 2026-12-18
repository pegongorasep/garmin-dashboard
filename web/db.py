"""Motor y sesiones de SQLAlchemy. Neon se duerme: pool chico y pre-ping.

Las rutas corren en hilos (40 a la vez) y una sesión conserva su conexión desde su primera consulta hasta el commit o el cierre,
aunque su petición esté esperando hilo (de `actual` a la ruta). Con un tope bajo, 40 hilos esperando conexión podrían dejar sin
hilo a quienes las tienen. Por eso: 5 conexiones fijas y hasta 40 extra (se cierran al devolverse). Cloud Run admite 80
peticiones a la vez: con 45 conexiones no alcanza para trabarse (harían falta 45 retenidas + 40 hilos esperando). Neon con
pooler las admite de sobra."""
import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


def crear_motor(url: str):
    if url.startswith("sqlite"):
        if ":memory:" in url or url in ("sqlite://", "sqlite:///"):
            return create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        return create_engine(url, connect_args={"check_same_thread": False})
    return create_engine(url, pool_size=5, max_overflow=40, pool_pre_ping=True, pool_recycle=300)


def crear_sesiones(motor) -> sessionmaker:
    return sessionmaker(bind=motor, expire_on_commit=False)


def deshacer(db, donde: str, e: BaseException | None = None, log: logging.Logger | None = None) -> None:
    """Rollback que nunca truena. Con `e`, deja `donde (TipoDeError)` en el log (pasa el `log` del módulo para conservar su nombre)."""
    if e is not None:
        (log or logging.getLogger(__name__)).warning("%s (%s)", donde, type(e).__name__)
    try:
        db.rollback()
    except Exception:   # noqa: BLE001
        pass
