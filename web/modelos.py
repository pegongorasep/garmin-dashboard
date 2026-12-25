"""Tablas. Fechas en UTC sin zona (naive); JSON como sa.JSON para que SQLite (pruebas) y Postgres (producción) valgan."""
from datetime import date, datetime, timezone

import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def ahora() -> datetime:
    """Ahora en UTC, sin zona (así se guarda todo)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Usuario(Base):
    __tablename__ = "usuarios"
    id: Mapped[int] = mapped_column(primary_key=True)
    correo: Mapped[str] = mapped_column(sa.String(320), unique=True)
    apodo: Mapped[str | None] = mapped_column(sa.String(80))
    es_admin: Mapped[bool] = mapped_column(default=False)
    creado: Mapped[datetime] = mapped_column(default=ahora)
    github_owner: Mapped[str | None] = mapped_column(sa.String(100))
    github_owner_id: Mapped[int | None] = mapped_column(sa.BigInteger)
    repo: Mapped[str | None] = mapped_column(sa.String(200))          # "owner/nombre"
    repo_id: Mapped[int | None] = mapped_column(sa.BigInteger, index=True)
    google_sub: Mapped[str | None] = mapped_column(sa.String(64), unique=True)   # login con Google
    apple_sub: Mapped[str | None] = mapped_column(sa.String(64), unique=True)   # Sign in with Apple (iOS app)
    sensor: Mapped[str] = mapped_column(sa.String(10), default="banda")   # banda | muñeca
    historial_desde: Mapped[str | None] = mapped_column(sa.String(10))    # pedido pendiente: la siguiente corrida lo baja
    idioma: Mapped[str | None] = mapped_column(sa.String(5))              # es | en; None = el del navegador
    unidades: Mapped[str | None] = mapped_column(sa.String(2))              # None = km | km | mi (unidad de distancia)
    letra: Mapped[str | None] = mapped_column(sa.String(12))              # None = normal | grande | muy_grande
    sin_plan: Mapped[bool] = mapped_column(default=False, server_default=sa.false())   # L1: sin plan de running (solo ver cómo va). Se fija en «¿Quieres un plan?» del onboarding (por defecto No = True); lo demás, con plan
    nombre: Mapped[str | None] = mapped_column(sa.String(60))             # G1: None = aún no lo ha dicho (se le pide en /perfil)
    apellido: Mapped[str | None] = mapped_column(sa.String(60))
    compartir_actividades: Mapped[bool] = mapped_column(default=True, server_default=sa.true())   # Social: los grupos ven mis actividades (apagado: solo totales de la semana)
    compartir_plan: Mapped[bool] = mapped_column(default=True, server_default=sa.true())          # Social: los grupos ven mi plan (calendario, etapa, avance)
    gh_instalacion: Mapped[int | None] = mapped_column(sa.BigInteger)   # Conexión: id de la instalación de la GitHub App; None = no conectado así
    historial_pendiente: Mapped[bool] = mapped_column(default=False, server_default=sa.false())   # Conexión: la comprobación salió bien y falta bajar el historial
    historial_hasta: Mapped[str | None] = mapped_column(sa.String(10))   # historial por bloques: último día del siguiente bloque (nulo = el primero, que acaba hoy)
    key_rechazada_desde: Mapped[datetime | None] = mapped_column()   # Conexión C11: Garmin rechazó la key desde este momento (None = bien); una subida buena lo limpia
    borrado: Mapped[datetime | None] = mapped_column()
    notificaciones: Mapped[bool | None] = mapped_column()   # R5: el interruptor de la cuenta. None = nunca elegido | True = encendidas | False = apagadas
    notificaciones_pausa_hasta: Mapped[datetime | None] = mapped_column()   # while in the future no push is sent (UTC, naive); None = not paused
    verificado: Mapped[datetime | None] = mapped_column()   # primera vez que entró de verdad (código, liga o Google); None = nunca (se limpia a las 24 h, web/cuentas_limpieza.py)
    ve_diseno: Mapped[bool | None] = mapped_column()   # el admin le dio permiso de ver /diseno (None = no; el admin lo ve siempre)
    viajes_en_orden: Mapped[bool | None] = mapped_column()   # O2 test switch for the new trips in order (None/False = off; the admin turns it on)
    suspendido: Mapped[datetime | None] = mapped_column()   # moderation: the admin suspended the account (sessions and tokens stop working); None = active
    reglas_aceptadas: Mapped[datetime | None] = mapped_column()   # terms of use: when the person accepted them (UTC); None = not yet
    reglas_version: Mapped[int | None] = mapped_column()   # terms of use: the version accepted (web/reglas_uso.py VERSION)
    fuentes_releer_n: Mapped[int] = mapped_column(default=0, server_default="0")   # per-account sync orders (web/sources/config.py): times asked to re-read (0 = only the global order)
    fuentes_dias: Mapped[int | None] = mapped_column(nullable=True)   # days of the last per-account re-read order
    fuentes_diag_n: Mapped[int] = mapped_column(default=0, server_default="0")   # times asked to send a diagnostic
    buscable_por_nombre: Mapped[bool] = mapped_column(default=True, server_default=sa.true())   # people search: off = found only by their exact @username
    usuario: Mapped[str | None] = mapped_column(sa.String(20), unique=True, index=True)   # @handle (web/usuario_nombre.py): lowercase, unique; NULL only for deleted/merged accounts
    fusionada_en: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"))   # merged: this account was absorbed by that one (web/fusion.py); it can no longer sign in and its rows stay intact
    # A GitHub copy let go because the phone already delivers the data (web/tube_farewell.py); all NULL when there is nothing pending
    former_repo: Mapped[str | None] = mapped_column(sa.String(200))
    former_repo_id: Mapped[int | None] = mapped_column(sa.BigInteger, index=True)
    tube_released_at: Mapped[datetime | None] = mapped_column()
    tube_retry_at: Mapped[datetime | None] = mapped_column()   # last time that copy knocked after the release
    tube_reminder_hidden_until: Mapped[datetime | None] = mapped_column()


class FotoPerfil(Base):
    """G1: foto ya recodificada (256x256, sin EXIF). En la base porque Cloud Run no tiene disco."""
    __tablename__ = "fotos_perfil"
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), primary_key=True)
    contenido: Mapped[bytes] = mapped_column(sa.LargeBinary)
    tipo: Mapped[str] = mapped_column(sa.String(20), default="image/webp")
    actualizada: Mapped[datetime] = mapped_column(default=ahora)


class Grupo(Base):
    """G2: grupo de amigos. Quien lo crea es el rol "admin" (rol en MiembroGrupo)."""
    __tablename__ = "grupos"
    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(sa.String(60))
    creado_por: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"))
    creado: Mapped[datetime] = mapped_column(default=ahora)
    viajes_en_orden: Mapped[bool | None] = mapped_column()   # O2 test switch, same as on Usuario (the whole group goes in one mode)


class MiembroGrupo(Base):
    __tablename__ = "miembros_grupo"
    __table_args__ = (sa.UniqueConstraint("grupo_id", "usuario_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    grupo_id: Mapped[int] = mapped_column(sa.ForeignKey("grupos.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    rol: Mapped[str] = mapped_column(sa.String(10), default="miembro")   # admin | miembro
    pausado: Mapped[bool] = mapped_column(default=False)                  # «Pausar lo que comparto» (G3 lo respeta)
    chat_silenciado: Mapped[bool] = mapped_column(default=False, server_default=sa.false())   # sin push del chat de este grupo
    unido: Mapped[datetime] = mapped_column(default=ahora)


class ChatMensaje(Base):
    """Chat del grupo. `persona` = texto de alguien; `auto` = aviso (corrida, ciudad...) con `dato` y texto armado al leer.
    `clave` única por grupo da idempotencia a los automáticos. Borrar deja `borrado` y quita texto (y autor al borrar la cuenta)."""
    __tablename__ = "chat_mensajes"
    __table_args__ = (sa.UniqueConstraint("grupo_id", "clave", name="uq_chat_grupo_clave"), sa.Index("ix_chat_grupo_id_id", "grupo_id", "id"))
    id: Mapped[int] = mapped_column(primary_key=True)
    grupo_id: Mapped[int] = mapped_column(sa.ForeignKey("grupos.id"), index=True)
    autor_id: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"), nullable=True)
    tipo: Mapped[str] = mapped_column(sa.String(10), default="persona")   # persona | auto
    texto: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    dato: Mapped[dict | None] = mapped_column(sa.JSON, nullable=True)
    clave: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    foto_clave: Mapped[str | None] = mapped_column(sa.String(60), nullable=True)   # objeto en fotos_chat (opaco); nulo al borrar la foto
    foto_ancho: Mapped[int | None] = mapped_column(nullable=True)   # se quedan al borrar el mensaje (cuentan para el tope diario)
    foto_alto: Mapped[int | None] = mapped_column(nullable=True)
    borrado: Mapped[bool] = mapped_column(default=False)
    creado: Mapped[datetime] = mapped_column(default=ahora)


class ChatReaccion(Base):
    __tablename__ = "chat_reacciones"
    __table_args__ = (sa.UniqueConstraint("mensaje_id", "usuario_id", "emoji"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    mensaje_id: Mapped[int] = mapped_column(sa.ForeignKey("chat_mensajes.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    emoji: Mapped[str] = mapped_column(sa.String(8))
    creada: Mapped[datetime] = mapped_column(default=ahora)


class ChatLeido(Base):
    """Hasta qué mensaje leyó la persona en un grupo y cuándo tuvo el chat abierto por última vez (`visto`: presencia para la push)."""
    __tablename__ = "chat_leido"
    __table_args__ = (sa.UniqueConstraint("grupo_id", "usuario_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    grupo_id: Mapped[int] = mapped_column(sa.ForeignKey("grupos.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    ultimo_id: Mapped[int] = mapped_column(default=0)
    visto: Mapped[datetime | None] = mapped_column(nullable=True)


class AvisoOculto(Base):
    """Un aviso del sitio que la persona dio por «Entendido». `huella` = lo que decía: si cambia, el aviso vuelve a salir."""
    __tablename__ = "avisos_ocultos"
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), primary_key=True)
    aviso_id: Mapped[str] = mapped_column(sa.String(20), primary_key=True)
    huella: Mapped[str] = mapped_column(sa.String(16))
    creado: Mapped[datetime] = mapped_column(default=ahora)


class SalidaGrupo(Base):
    """Left or was removed from a group: what the person is told when they come back («Saliste de Familia» / «Ya no estás en Familia»).
    `motivo`: salio | salio_solo (the last member: the group was deleted) | quitado. The name is copied (the group may be gone); it is shown for a few days and dies with the account."""
    __tablename__ = "salidas_grupo"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    grupo_nombre: Mapped[str] = mapped_column(sa.String(60))
    motivo: Mapped[str] = mapped_column(sa.String(10))
    creado: Mapped[datetime] = mapped_column(default=ahora)


class Logro(Base):
    """Un logro que la persona ya tiene: `semana` (clave = lunes AAAA-MM-DD) o `plan` (clave = inicio del plan). Una fila por usuario+tipo+clave.
    Las carreras no se guardan: se cuentan en vivo de `data.json`. Ver `logros.py`."""
    __tablename__ = "logros"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "tipo", "clave", name="uq_logros_usuario_tipo_clave"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    tipo: Mapped[str] = mapped_column(sa.String(20))
    clave: Mapped[str] = mapped_column(sa.String(40))
    fecha: Mapped[date] = mapped_column(sa.Date)
    detalle: Mapped[dict] = mapped_column(sa.JSON, default=dict)
    creado: Mapped[datetime] = mapped_column(default=ahora)


class LecturaInbody(Base):
    """Una lectura de la hoja de InBody con Haiku (solo cuenta para el tope mensual; no guarda el archivo ni lo leído)."""
    __tablename__ = "lecturas_inbody"
    __table_args__ = (sa.Index("ix_lecturas_inbody_usuario_creada", "usuario_id", "creada"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"))
    creada: Mapped[datetime] = mapped_column(default=ahora)


class FormatoVisto(Base):
    """Una hoja o CSV con datos que el catálogo no conoce: la etiqueta de la báscula y los nombres de esos datos, nunca valores ni el archivo.
    Único por (firma, persona); `veces` cuenta las subidas."""
    __tablename__ = "formatos_vistos"
    __table_args__ = (sa.UniqueConstraint("firma", "usuario_id", name="uq_formatos_vistos_firma_usuario"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    firma: Mapped[str] = mapped_column(sa.String(32))
    tipo: Mapped[str] = mapped_column(sa.String(8))   # csv | excel | foto
    modelo_leido: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    encabezados: Mapped[list | None] = mapped_column(sa.JSON, nullable=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id", ondelete="CASCADE"))
    veces: Mapped[int] = mapped_column(default=1)
    primera: Mapped[datetime] = mapped_column(default=ahora)
    ultima: Mapped[datetime] = mapped_column(default=ahora)


class ReaccionActividad(Base):
    """Social S3: emoji de una persona (`de_id`) a una actividad de otra (`dueno_id`). `clave` es opaca (HMAC con la SECRET_KEY),
    nunca un ID de Garmin. Si la actividad cambia (sesión encadenada que crece), su clave cambia y las reacciones no la siguen."""
    __tablename__ = "reacciones_actividad"
    __table_args__ = (sa.UniqueConstraint("clave", "dueno_id", "de_id", "emoji"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    clave: Mapped[str] = mapped_column(sa.String(32), index=True)
    dueno_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    de_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    emoji: Mapped[str] = mapped_column(sa.String(8))
    creada: Mapped[datetime] = mapped_column(default=ahora)


class Sincronizacion(Base):
    """Conexión: una corrida del workflow de la persona. tipo: comprobacion|historial|normal|treinta|programada;
    estado: esperando|corriendo|ok|error; error: sin_key|nombre_mal|key_rechazada|otra;
    paso: arranca|prepara|busca|encuentra|detalles|salud|sube|termina."""
    __tablename__ = "sincronizaciones"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    tipo: Mapped[str] = mapped_column(sa.String(16))
    estado: Mapped[str] = mapped_column(sa.String(12), default="esperando")
    error: Mapped[str | None] = mapped_column(sa.String(32))
    paso: Mapped[str | None] = mapped_column(sa.String(16))
    hechos: Mapped[int | None] = mapped_column()
    total: Mapped[int | None] = mapped_column()
    nuevas: Mapped[int | None] = mapped_column()
    run_id: Mapped[int | None] = mapped_column(sa.BigInteger, index=True)
    creada: Mapped[datetime] = mapped_column(default=ahora)
    actualizada: Mapped[datetime] = mapped_column(default=ahora)
    terminada: Mapped[datetime | None] = mapped_column()
    hasta: Mapped[str | None] = mapped_column(sa.String(10))   # historial por bloques: último día del bloque de esta corrida (nulo = todo de golpe)


class Comentario(Base):
    """Social S4: comentario de una persona (`autor_id`) en una actividad de otra (`dueno_id`), colgado de la misma clave opaca que
    las reacciones. Texto plano, ≤ 280 caracteres."""
    __tablename__ = "comentarios_actividad"
    id: Mapped[int] = mapped_column(primary_key=True)
    clave: Mapped[str] = mapped_column(sa.String(32), index=True)
    dueno_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    autor_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    texto: Mapped[str] = mapped_column(sa.String(280))
    creado: Mapped[datetime] = mapped_column(default=ahora)


class InvitacionGrupo(Base):
    """Liga para unirse a un grupo; solo se guarda el hash. Vale varias veces hasta que expira."""
    __tablename__ = "invitaciones_grupo"
    token_hash: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    grupo_id: Mapped[int] = mapped_column(sa.ForeignKey("grupos.id"), index=True)
    creada_por: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"))
    creada: Mapped[datetime] = mapped_column(default=ahora)
    expira: Mapped[datetime] = mapped_column()


class InvitacionPersona(Base):
    """Invitation to a group sent to a person found by search (docs/PLAN_USUARIOS.md). estado: pendiente|aceptada|rechazada|vencida|cancelada.
    One pending row per (group, invitee); rows are history afterwards (the 30-day «no, gracias» memory lives here)."""
    __tablename__ = "invitaciones_persona"
    __table_args__ = (sa.Index("uq_invpersona_pendiente", "grupo_id", "para_id", unique=True,
                               sqlite_where=sa.text("estado = 'pendiente'"), postgresql_where=sa.text("estado = 'pendiente'")),)
    id: Mapped[int] = mapped_column(primary_key=True)
    grupo_id: Mapped[int] = mapped_column(sa.ForeignKey("grupos.id"), index=True)
    de_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    para_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    estado: Mapped[str] = mapped_column(sa.String(12), default="pendiente")
    creada: Mapped[datetime] = mapped_column(default=ahora)
    respondida: Mapped[datetime | None] = mapped_column()
    vence: Mapped[datetime] = mapped_column()


class Invitacion(Base):
    __tablename__ = "invitaciones"
    token_hash: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    creada_por: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"))
    nota: Mapped[str | None] = mapped_column(sa.String(200))
    creada: Mapped[datetime] = mapped_column(default=ahora)
    expira: Mapped[datetime] = mapped_column()
    usada_por: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"))
    usada_en: Mapped[datetime | None] = mapped_column()


class LigaLogin(Base):
    __tablename__ = "ligas_login"
    token_hash: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    creada: Mapped[datetime] = mapped_column(default=ahora)
    expira: Mapped[datetime] = mapped_column()
    usada_en: Mapped[datetime | None] = mapped_column()


class CodigoLogin(Base):
    __tablename__ = "codigos_login"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    codigo_hash: Mapped[str] = mapped_column(sa.String(64))   # HMAC del código con la SECRET_KEY; el código no se guarda
    creada: Mapped[datetime] = mapped_column(default=ahora)
    expira: Mapped[datetime] = mapped_column()
    intentos: Mapped[int] = mapped_column(default=0)
    usada_en: Mapped[datetime | None] = mapped_column()


class Sesion(Base):
    __tablename__ = "sesiones"
    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True)   # sha256 del valor de la cookie
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    creada: Mapped[datetime] = mapped_column(default=ahora)
    expira: Mapped[datetime] = mapped_column()
    ultima_vez: Mapped[datetime] = mapped_column(default=ahora)


class Consentimiento(Base):
    __tablename__ = "consentimientos"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    version_aviso: Mapped[str] = mapped_column(sa.String(20))
    fecha: Mapped[datetime] = mapped_column(default=ahora)


class DatoGarmin(Base):
    __tablename__ = "datos_garmin"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "tipo", "clave"),)
    id: Mapped[int] = mapped_column(primary_key=True)   # el orden de inserción es el orden de lectura
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    tipo: Mapped[str] = mapped_column(sa.String(20))    # actividad detalle dia sueno hrv zonas historial meta
    clave: Mapped[str] = mapped_column(sa.String(64))
    contenido: Mapped[dict | list] = mapped_column(sa.JSON)
    actualizado: Mapped[datetime] = mapped_column(default=ahora)


class Subida(Base):
    __tablename__ = "subidas"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    fecha: Mapped[datetime] = mapped_column(default=ahora)
    motor: Mapped[str | None] = mapped_column(sa.String(64))
    bytes: Mapped[int] = mapped_column(default=0)
    ok: Mapped[bool] = mapped_column(default=True)
    error: Mapped[str | None] = mapped_column(sa.Text)


class Ajustes(Base):
    __tablename__ = "ajustes"
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), primary_key=True)
    config: Mapped[dict] = mapped_column(sa.JSON)   # mismo formato que config.yaml
    version: Mapped[int] = mapped_column(default=1)
    actualizado: Mapped[datetime] = mapped_column(default=ahora)


class Plan(Base):
    __tablename__ = "planes"
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), primary_key=True)
    plan: Mapped[dict] = mapped_column(sa.JSON)     # formato de plan.json
    version: Mapped[int] = mapped_column(default=1)
    actualizado: Mapped[datetime] = mapped_column(default=ahora)


class InBody(Base):
    __tablename__ = "inbody"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    fecha: Mapped[str] = mapped_column(sa.String(10))
    valores: Mapped[dict] = mapped_column(sa.JSON)  # una medición (forma de `dashboard/basculas/forma.py`)
    actualizado: Mapped[datetime] = mapped_column(default=ahora)


class ActividadManual(Base):
    """Actividad registrada a mano (E4). La nota es privada: la ven la persona y su coach, nunca el motor ni los grupos."""
    __tablename__ = "actividades_manuales"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "origen", "source_id", name="uq_actividad_fuente"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    fecha: Mapped[date] = mapped_column(sa.Date)
    tipo: Mapped[str] = mapped_column(sa.String(30))
    distancia_m: Mapped[int | None] = mapped_column()
    duracion_s: Mapped[int] = mapped_column()
    esfuerzo: Mapped[int | None] = mapped_column()
    fc_prom: Mapped[int | None] = mapped_column()
    fc_max: Mapped[int | None] = mapped_column()   # only from phone sources (web/sources)
    source_id: Mapped[str | None] = mapped_column(sa.String(128))   # id in the source (Health Connect / Apple Health); with `origen` = hc | apple
    nota: Mapped[str | None] = mapped_column(sa.String(280))
    sesion: Mapped[str | None] = mapped_column(sa.String(40))   # id de la sesión del plan que eligió (solo correr); None = la app decide
    origen: Mapped[str] = mapped_column(sa.String(10), default="mano", server_default="mano")   # «mano» o «app» (salida con GPS)
    salida_id: Mapped[str | None] = mapped_column(sa.String(36), unique=True)   # UUID que genera el celular; idempotencia
    inicio: Mapped[datetime | None] = mapped_column()   # UTC naive; solo salidas de la app
    fin: Mapped[datetime | None] = mapped_column()
    zona: Mapped[str | None] = mapped_column(sa.String(64))   # IANA zone of the activity (phone sources and outings); None = unknown
    pausa_manual_s: Mapped[int | None] = mapped_column()   # phone sources: seconds paused by the person (duracion_s already excludes them)
    pausa_auto_s: Mapped[int | None] = mapped_column()   # seconds paused by the watch on its own (they count as time)
    pausa_s: Mapped[int | None] = mapped_column()   # seconds paused when the source cannot tell the kind (excluded from duracion_s)
    tipo_origen: Mapped[int | None] = mapped_column()   # phone sources: raw exercise type code of the platform (not used yet)
    pausas: Mapped[list | None] = mapped_column(sa.JSON)   # phone sources: [[kind, from_s, to_s]] (not used yet)
    extras: Mapped[dict | None] = mapped_column(sa.JSON)   # phone sources: workout metadata the server asked for (not used yet)
    oculta: Mapped[bool] = mapped_column(default=False, server_default=sa.false())   # duplicada con Garmin: no cuenta ni se muestra
    creada: Mapped[datetime] = mapped_column(default=ahora)
    actualizada: Mapped[datetime] = mapped_column(default=ahora)


class RutaSalida(Base):
    """Los puntos GPS de una salida de la app. Solo la persona los ve: nunca salen en data.json, feed, grupo ni coach."""
    __tablename__ = "rutas_salida"
    id: Mapped[int] = mapped_column(primary_key=True)
    actividad_id: Mapped[int] = mapped_column(sa.ForeignKey("actividades_manuales.id"), unique=True)
    puntos: Mapped[list] = mapped_column(sa.JSON)
    resumen: Mapped[dict | None] = mapped_column(sa.JSON)   # lo que respondió el servidor (y la zona), para repetir la respuesta


class ActivityHeartRate(Base):
    """Heart-rate samples [[seconds_from_start, bpm], ...] of a phone-source activity. Private: never in data.json, feed, groups or coach."""
    __tablename__ = "activity_heart_rate"
    id: Mapped[int] = mapped_column(primary_key=True)
    actividad_id: Mapped[int] = mapped_column(sa.ForeignKey("actividades_manuales.id"), unique=True)
    samples: Mapped[list] = mapped_column(sa.JSON)


class RestingHeartRate(Base):
    """Resting heart rate per person per day, from a phone source."""
    __tablename__ = "resting_heart_rate"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "fecha"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    fecha: Mapped[date] = mapped_column(sa.Date)
    bpm: Mapped[int] = mapped_column()
    fuente: Mapped[str] = mapped_column(sa.String(10))


class Noche(Base):
    """One night of sleep and HRV per person, built from a phone source (`dashboard/metricas/noches.py`). Private."""
    __tablename__ = "noches"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "fecha"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    fecha: Mapped[date] = mapped_column(sa.Date)   # the morning the night ends
    dormido_s: Mapped[int | None] = mapped_column()
    profundo_s: Mapped[int | None] = mapped_column()
    ligero_s: Mapped[int | None] = mapped_column()
    rem_s: Mapped[int | None] = mapped_column()
    despierto_s: Mapped[int | None] = mapped_column()
    vfc_ms: Mapped[float | None] = mapped_column(sa.Float)
    vfc_tipo: Mapped[str | None] = mapped_column(sa.String(5))   # sdnn (Apple) | rmssd (Health Connect): never mixed
    fuente: Mapped[str] = mapped_column(sa.String(10))
    app: Mapped[str | None] = mapped_column(sa.String(80))
    actualizado: Mapped[datetime] = mapped_column(default=ahora)


class SourceDiagnostic(Base):
    """Small whitelisted diagnostic dict sent with each upload; only the last few per person are kept (`web.cli diagnostico-fuentes`)."""
    __tablename__ = "source_diagnostics"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    fuente: Mapped[str] = mapped_column(sa.String(10))
    datos: Mapped[dict] = mapped_column(sa.JSON)
    creado: Mapped[datetime] = mapped_column(default=ahora)


class Cambio(Base):
    __tablename__ = "cambios"
    id: Mapped[int] = mapped_column(primary_key=True)
    atleta_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    autor_id: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"))
    via: Mapped[str] = mapped_column(sa.String(10))   # web ia coach sistema
    descripcion: Mapped[str] = mapped_column(sa.Text)
    antes: Mapped[dict | list | None] = mapped_column(sa.JSON)
    despues: Mapped[dict | list | None] = mapped_column(sa.JSON)
    fecha: Mapped[datetime] = mapped_column(default=ahora)
    visto: Mapped[bool] = mapped_column(default=False)
    deshecho_por: Mapped[int | None] = mapped_column()
    nota: Mapped[str | None] = mapped_column(sa.Text)   # resumen en lenguaje normal que escribe la IA


class Coach(Base):
    __tablename__ = "coaches"
    __table_args__ = (sa.UniqueConstraint("atleta_id", "coach_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    atleta_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    coach_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    creado: Mapped[datetime] = mapped_column(default=ahora)


class CacheData(Base):
    __tablename__ = "cache_data"
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), primary_key=True)
    contenido: Mapped[dict] = mapped_column(sa.JSON)
    calculado: Mapped[datetime] = mapped_column(default=ahora)
    huella: Mapped[str] = mapped_column(sa.String(64))


class ClienteOAuth(Base):
    """F6a: cliente registrado de forma dinámica (RFC 7591), público (sin secreto)."""
    __tablename__ = "oauth_clientes"
    client_id: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    nombre: Mapped[str] = mapped_column(sa.String(100))
    redirect_uris: Mapped[list] = mapped_column(sa.JSON)
    creado: Mapped[datetime] = mapped_column(default=ahora)


class CodigoOAuth(Base):
    """Código de autorización: solo su hash, de un solo uso, vence en 10 minutos."""
    __tablename__ = "oauth_codigos"
    codigo_hash: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    client_id: Mapped[str] = mapped_column(sa.ForeignKey("oauth_clientes.client_id"))
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    redirect_uri: Mapped[str] = mapped_column(sa.String(500))
    code_challenge: Mapped[str] = mapped_column(sa.String(128))
    resource: Mapped[str | None] = mapped_column(sa.String(500))
    expira: Mapped[datetime] = mapped_column()
    usado_en: Mapped[datetime | None] = mapped_column()


class TokenOAuth(Base):
    """Un par acceso/refresh por conexión. Solo hashes; el refresh rota en cada uso (se reescribe la misma fila)."""
    __tablename__ = "oauth_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[str] = mapped_column(sa.ForeignKey("oauth_clientes.client_id"))
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    acceso_hash: Mapped[str] = mapped_column(sa.String(64), unique=True)
    refresh_hash: Mapped[str] = mapped_column(sa.String(64), unique=True)
    resource: Mapped[str | None] = mapped_column(sa.String(500))
    creado: Mapped[datetime] = mapped_column(default=ahora)
    expira_acceso: Mapped[datetime] = mapped_column()
    expira_refresh: Mapped[datetime] = mapped_column()
    ultimo_uso: Mapped[datetime | None] = mapped_column()


class CuentaBorrada(Base):
    """F7a: registro anónimo de una cuenta borrada: solo la fecha, ningún dato de la persona."""
    __tablename__ = "cuentas_borradas"
    id: Mapped[int] = mapped_column(primary_key=True)
    fecha: Mapped[datetime] = mapped_column(default=ahora)


class SuscripcionPush(Base):
    """N1: un dispositivo suscrito a notificaciones. Va ligado a la sesión con la que se suscribió (hash, como en `sesiones`)."""
    __tablename__ = "suscripciones_push"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    sesion_id: Mapped[str] = mapped_column(sa.String(64), index=True)
    endpoint: Mapped[str] = mapped_column(sa.String(1000), unique=True)
    p256dh: Mapped[str] = mapped_column(sa.String(100))
    auth: Mapped[str] = mapped_column(sa.String(40))
    creada: Mapped[datetime] = mapped_column(default=ahora)


class Dispositivo(Base):
    """N3: un teléfono con la app nativa (token FCM). Ligado a la sesión con la que se registró (hash)."""
    __tablename__ = "dispositivos"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    sesion_id: Mapped[str] = mapped_column(sa.String(64), index=True)
    token: Mapped[str] = mapped_column(sa.String(500), unique=True)
    plataforma: Mapped[str] = mapped_column(sa.String(10))
    creado: Mapped[datetime] = mapped_column(default=ahora)
    ultimo_uso: Mapped[datetime] = mapped_column(default=ahora)


class ConexionFuente(Base):
    """A1: key of one Health connection on a phone. Sent as `X-Ahi-Conexion` on every upload; only its sha256 is stored."""
    __tablename__ = "conexiones_fuente"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    key_hash: Mapped[str] = mapped_column(sa.String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=ahora)
    last_used_at: Mapped[datetime | None] = mapped_column(nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(nullable=True)


class NotificacionApagada(Base):
    """N1: tipos de aviso que la persona apagó (social, coach, corrida, semana). Sin fila = prendido."""
    __tablename__ = "notificaciones_apagadas"
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), primary_key=True)
    tipo: Mapped[str] = mapped_column(sa.String(20), primary_key=True)


class NotificacionEnviada(Base):
    """N1: lo que ya se avisó (clave única por persona) para no repetir."""
    __tablename__ = "notificaciones_enviadas"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "clave"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    clave: Mapped[str] = mapped_column(sa.String(120))
    fecha: Mapped[datetime] = mapped_column(default=ahora)


class Lectura(Base):
    """Aprende: lo que cada persona marcó como leído (privado; una fila por persona y artículo). `fecha` = cuándo se marcó."""
    __tablename__ = "lecturas"
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), primary_key=True)
    articulo: Mapped[str] = mapped_column(sa.String(60), primary_key=True)
    leida: Mapped[bool] = mapped_column(default=True)
    fecha: Mapped[datetime] = mapped_column(default=ahora)


class Viaje(Base):
    """Tu viaje: el recorrido de una persona o de un grupo (uno de los dos). `ruta` = la actual (None al llegar o al abandonarla: entonces
    `abandonado` es True hasta que se escoja otra; None = no); `desde` = el día que empezó."""
    __tablename__ = "viajes"
    __table_args__ = (sa.CheckConstraint("(usuario_id IS NULL) <> (grupo_id IS NULL)", name="ck_viajes_uno"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"), unique=True)
    grupo_id: Mapped[int | None] = mapped_column(sa.ForeignKey("grupos.id"), unique=True)
    pais: Mapped[str] = mapped_column(sa.String(20))
    ruta: Mapped[str | None] = mapped_column(sa.String(30))
    desde: Mapped[date] = mapped_column(sa.Date)
    creado: Mapped[datetime] = mapped_column(default=ahora)
    abandonado: Mapped[bool | None] = mapped_column()
    sentido: Mapped[str | None] = mapped_column(sa.String(10))   # de la ruta actual: «ida» (o nulo) | «regreso»
    llegada: Mapped[date | None] = mapped_column(sa.Date)   # solo grupo: la fecha de la última llegada (la tarjeta de Hoy)


class ViajeTramo(Base):
    """Un tramo de un viaje. Sus km = `km_fijo` o, mientras sigue sumando (`km_fijo` nulo), las actividades con fecha >= `desde` menos
    `descuento_km` (nunca menos de 0). `previo_km` = lo del día `desde` que ya estaba hecho al abrirlo: se quita solo de ese día, antes
    del descuento. `usuario_id` nulo = la cuenta se borró (o, de grupo, nadie compartía al elegir la ruta).
    `sentido`: «ida» (o nulo) | «regreso»; los km de una ruta se guardan aparte en cada sentido.
    `abierto` acota el descuento: lo gastado antes no puede ser más que lo que existía ese día (`viaje_km.descuento_de`).
    `lugares_km` es la marca de `viaje_lugares`: abierto, hasta qué km de la vuelta ya se anotaron los lugares; -1 = cerrado y ya anotado."""
    __tablename__ = "viaje_tramos"
    id: Mapped[int] = mapped_column(primary_key=True)
    viaje_id: Mapped[int] = mapped_column(sa.ForeignKey("viajes.id"), index=True)
    ruta: Mapped[str] = mapped_column(sa.String(30))
    usuario_id: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    desde: Mapped[date] = mapped_column(sa.Date)
    descuento_km: Mapped[float] = mapped_column(default=0.0)
    km_fijo: Mapped[float | None] = mapped_column()
    cerrado: Mapped[bool] = mapped_column(default=False)
    terminado: Mapped[bool] = mapped_column(default=False)   # de grupo: la vuelta a esa ruta ya se completó (ya no suma al avance)
    lugares_km: Mapped[float | None] = mapped_column()
    pasos_sello: Mapped[bool | None] = mapped_column(default=True)   # nulo = de antes del sello de paso: se revisa una vez hacia atrás
    creado: Mapped[datetime] = mapped_column(default=ahora)
    previo_km: Mapped[float | None] = mapped_column()
    sentido: Mapped[str | None] = mapped_column(sa.String(10))
    abierto: Mapped[date | None] = mapped_column(sa.Date)   # the person's local day this tramo was opened (nulo = de antes: `creado`)
    auto_inicio: Mapped[bool | None] = mapped_column()   # started by the system because nobody chose after an arrival (see `viaje_estado.auto_iniciar`)
    traido_km: Mapped[float | None] = mapped_column()   # leftover km applied to this tramo when it was opened (what the card says it started with)
    retenido_km: Mapped[float | None] = mapped_column()   # leftover km that did not fit: kept saved (not counted here) for the next route
    repite: Mapped[bool | None] = mapped_column()   # ordered trips: opened on a stage already done (a repeat / another lap); null = no
    km_ruta: Mapped[float | None] = mapped_column()   # length of the trip this tramo belongs to, fixed when it started (group: km per person x members); null = before the levels: the old route (`web/viaje_largo.py`)


class Sello(Base):
    """Sello del pasaporte: uno por persona, ruta y origen (`clave` = «p» personal o «g<id>» de grupo). Se conserva para siempre:
    sin llave foránea al grupo (`grupo_nombre` se copia). `fecha` = la primera llegada; `idas` y `regresos` = cuántas veces se completó
    en cada sentido. Pasar por el destino de otra ruta del país (ya recorriste toda) también da su sello (`viaje_lugares`)."""
    __tablename__ = "sellos"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "ruta", "clave"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    pais: Mapped[str] = mapped_column(sa.String(20))
    ruta: Mapped[str] = mapped_column(sa.String(30))
    clave: Mapped[str] = mapped_column(sa.String(20))
    grupo_nombre: Mapped[str | None] = mapped_column(sa.String(60))
    fecha: Mapped[date] = mapped_column(sa.Date)
    idas: Mapped[int] = mapped_column(default=1, server_default="1")
    regresos: Mapped[int] = mapped_column(default=0, server_default="0")
    de_paso: Mapped[bool | None] = mapped_column()   # True = se ganó al pasar por el destino de esta ruta, sin llegar a ella; la llegada real lo quita
    ultima: Mapped[date | None] = mapped_column(sa.Date)   # the day of the latest real arrival (never «de paso»); null in old rows: `fecha` stands in
    ultimo_sentido: Mapped[str | None] = mapped_column(sa.String(8))   # «ida» | «regreso» of that arrival; null: «ida»


class VestuarioPuesto(Base):
    """Lo que la persona eligió llevar puesto en una ranura de una zona (docs/PLAN_VESTUARIO.md 6b): `cosa` nula = la ranura vacía. `ultima` = la cosa
    ganada más nueva de esa ranura al elegir: si llega otra más nueva, la elección ya no cuenta (lo nuevo se pone solo)."""
    __tablename__ = "vestuario_puesto"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "zona", "ranura"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    zona: Mapped[str] = mapped_column(sa.String(20))
    ranura: Mapped[str] = mapped_column(sa.String(20))
    cosa: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)
    ultima: Mapped[str | None] = mapped_column(sa.String(40), nullable=True)
    creado: Mapped[datetime] = mapped_column(sa.DateTime, default=ahora)
    actualizado: Mapped[datetime] = mapped_column(sa.DateTime, default=ahora, onupdate=ahora)


class Premio(Base):
    """A prize won in a zone (docs/PLAN_BAILES.md): `clave` = baile1|baile2|baile3|mascota|oro. Never deleted. `fecha` = the day it was won;
    `eleccion` = the pet chosen (only for mascota, null until chosen, then forever); `avisado` = whether its notices are already handled (B7).
    The row (zona «_», clave «inicio») marks that the person was already revised once (the silent backfill at launch)."""
    __tablename__ = "premios"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "zona", "clave"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    zona: Mapped[str] = mapped_column(sa.String(20))
    clave: Mapped[str] = mapped_column(sa.String(10))
    fecha: Mapped[date] = mapped_column(sa.Date)
    eleccion: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)
    avisado: Mapped[bool] = mapped_column(default=False, server_default=sa.false())
    creado: Mapped[datetime] = mapped_column(sa.DateTime, default=ahora)


class PremioKm(Base):
    """Receipt of the km a person got from one `ViajeTramo` (docs/PLAN_BAILES.md B8), per zone. `tramo_id` has no FK: the tramo may be deleted
    (group deleted) and the receipt stays frozen. `grupo_id` null = personal viaje. Prize km per zone = the sum of the person's receipts."""
    __tablename__ = "premios_km"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "tramo_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    tramo_id: Mapped[int] = mapped_column(sa.Integer)
    zona: Mapped[str] = mapped_column(sa.String(20))
    grupo_id: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    km: Mapped[float] = mapped_column(sa.Float, default=0.0)
    actualizado: Mapped[datetime] = mapped_column(sa.DateTime, default=ahora, onupdate=ahora)


class PasoLugar(Base):
    """La fecha en que una persona pasó por un lugar de Tu viaje (id del yaml), una por lugar, ruta y origen (`clave` como en `Sello`).
    Se conserva aunque se borre la corrida o el grupo. Hoy no se muestra ni sale por la API (solo en «descargar mis datos»)."""
    __tablename__ = "pasos_lugar"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "ruta", "clave", "lugar"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    pais: Mapped[str] = mapped_column(sa.String(20))
    ruta: Mapped[str] = mapped_column(sa.String(30))
    clave: Mapped[str] = mapped_column(sa.String(20))
    lugar: Mapped[str] = mapped_column(sa.String(30))
    fecha: Mapped[date] = mapped_column(sa.Date)


class UsoDiario(Base):
    """Cuántas veces, en un día local de la persona, abrió la app (`abrir`; `app` si estaba instalada), entró a una pantalla (`p:<pantalla>`) o tocó una notificación
    (`push:<tipo>`). Solo contadores: sin hora, IP, navegador ni texto. Se borra lo de más de 90 días (docs/PLAN_USO.md)."""
    __tablename__ = "uso_diario"
    __table_args__ = (sa.UniqueConstraint("usuario_id", "dia", "evento"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    dia: Mapped[date] = mapped_column(sa.Date, index=True)
    evento: Mapped[str] = mapped_column(sa.String(30))
    veces: Mapped[int] = mapped_column(default=1)


class Bloqueo(Base):
    """Moderation: `bloqueador_id` blocked `bloqueado_id`. Neither sees the other's content (`moderation.hidden`); one row per pair."""
    __tablename__ = "bloqueos"
    __table_args__ = (sa.UniqueConstraint("bloqueador_id", "bloqueado_id", name="uq_bloqueo_par"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    bloqueador_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    bloqueado_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    creado: Mapped[datetime] = mapped_column(default=ahora)


class Reporte(Base):
    """Moderation: one person reporting a piece of content or another person. One report per (reporter, kind, target)."""
    __tablename__ = "reportes"
    __table_args__ = (sa.UniqueConstraint("reportante_id", "tipo", "objetivo_id", name="uq_reporte_unico"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    reportante_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    tipo: Mapped[str] = mapped_column(sa.String(16))        # chat_mensaje | chat_foto | comentario | persona
    objetivo_id: Mapped[int] = mapped_column()              # message id, comment id or user id (persona)
    reportado_id: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)   # author of the content (or the person)
    grupo_id: Mapped[int | None] = mapped_column()          # group of the chat message, when there is one
    motivo: Mapped[str] = mapped_column(sa.String(10))      # ofensivo | spam | otro
    nota: Mapped[str | None] = mapped_column(sa.String(500))
    creado: Mapped[datetime] = mapped_column(default=ahora, index=True)
    estado: Mapped[str] = mapped_column(sa.String(10), default="abierto", index=True)   # abierto | descartado | atendido
    resuelto_por: Mapped[int | None] = mapped_column(sa.ForeignKey("usuarios.id"))
    resuelto_en: Mapped[datetime | None] = mapped_column()


class CorreoCuenta(Base):
    """Extra verified email of an account (the main one is `usuarios.correo`); signing in with it reaches the same account."""
    __tablename__ = "correos_cuenta"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    correo: Mapped[str] = mapped_column(sa.String(320), unique=True)
    verificado_en: Mapped[datetime | None] = mapped_column(default=None)
    creado: Mapped[datetime] = mapped_column(default=ahora)


class PruebaCorreo(Base):
    """Proof (6-digit code sent to `correo`) that the requester owns that email: to add it or to merge accounts.
    Bound to the requesting account and session. `verificado_en` set = the code was right (kept, valid until `expira`)."""
    __tablename__ = "pruebas_correo"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    correo: Mapped[str] = mapped_column(sa.String(320), index=True)
    codigo_hash: Mapped[str] = mapped_column(sa.String(64))
    sesion_hash: Mapped[str | None] = mapped_column(sa.String(64), default=None)
    creado: Mapped[datetime] = mapped_column(default=ahora)
    expira: Mapped[datetime] = mapped_column()
    intentos: Mapped[int] = mapped_column(default=0)
    verificado_en: Mapped[datetime | None] = mapped_column(default=None)
    usada_en: Mapped[datetime | None] = mapped_column(default=None)
    tipo: Mapped[str] = mapped_column(sa.String(10), default="correo", server_default="correo")   # correo | google | apple: what proves the other account (for google/apple, `correo` holds "<tipo>:<sub>")


class BoletoApple(Base):
    """One-use ticket between Apple's cross-site form_post and our same-site continuation (web/apple_web.py). Stores only what the
    identity token proved (sub, email), hashed lookup, bound to the state cookie. Rows are tiny and expire in 2 minutes."""
    __tablename__ = "boletos_apple"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(sa.String(64), unique=True)
    estado_hash: Mapped[str] = mapped_column(sa.String(64))
    claims: Mapped[dict] = mapped_column(sa.JSON)
    ligar: Mapped[bool] = mapped_column(default=False, server_default=sa.false())
    expira: Mapped[datetime] = mapped_column()
    usada_en: Mapped[datetime | None] = mapped_column(default=None)


class RegistroPendiente(Base):
    """A sign-in that WOULD create an account, parked until the person answers «¿Es tu primera vez?» (web/registro_nuevo.py).
    The identity is already verified (emailed code entered, or Google/Apple token checked); `token_hash` is set when it is.
    `usuario_id` is filled once «soy nuevo» created the account; `usado_en` once it is spent (created or attached to an old account)."""
    __tablename__ = "registros_pendientes"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str | None] = mapped_column(sa.String(64), unique=True, default=None)
    metodo: Mapped[str] = mapped_column(sa.String(10))   # correo | google | apple
    correo: Mapped[str] = mapped_column(sa.String(320), index=True)
    sub: Mapped[str | None] = mapped_column(sa.String(255), default=None)
    invitacion_hash: Mapped[str | None] = mapped_column(sa.String(64), default=None)
    reglas: Mapped[bool] = mapped_column(default=False, server_default=sa.false())
    desde_app: Mapped[bool] = mapped_column(default=False, server_default=sa.false())
    codigo_hash: Mapped[str | None] = mapped_column(sa.String(64), default=None)   # email method: the code is pending until verified
    intentos: Mapped[int] = mapped_column(default=0, server_default="0")
    verificado_en: Mapped[datetime | None] = mapped_column(default=None)
    tiene_cuenta_en: Mapped[datetime | None] = mapped_column(default=None)   # «Ya tengo cuenta» chosen: attaching is now allowed
    creado: Mapped[datetime] = mapped_column(default=ahora)
    expira: Mapped[datetime] = mapped_column()
    usado_en: Mapped[datetime | None] = mapped_column(default=None)
    usuario_id: Mapped[int | None] = mapped_column(default=None)


class Fusion(Base):
    """A merge of two accounts (web/fusion.py): `absorbida_id` was folded into `queda_id`. `movido` lists exactly what moved (emails,
    subs, devices, group memberships), so `fusion.deshacer` can reverse it. Nothing is ever deleted by a merge."""
    __tablename__ = "fusiones"
    id: Mapped[int] = mapped_column(primary_key=True)
    queda_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    absorbida_id: Mapped[int] = mapped_column(sa.ForeignKey("usuarios.id"), index=True)
    creado: Mapped[datetime] = mapped_column(default=ahora)
    metodo: Mapped[str] = mapped_column(sa.String(10))   # correo | google | apple | admin
    movido: Mapped[dict] = mapped_column(sa.JSON, default=dict)
    deshecha_en: Mapped[datetime | None] = mapped_column(default=None)
    deshacer_token_hash: Mapped[str | None] = mapped_column(sa.String(64), index=True, default=None)   # hash of the one-use undo link token


from . import usuario_nombre  # noqa: E402  (registers the hook that gives every new account a @handle)

usuario_nombre.instalar()
