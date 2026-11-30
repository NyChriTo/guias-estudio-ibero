"""Configuración leída de variables de entorno (o de un archivo .env)."""
import os
from datetime import timedelta


def _cargar_env(ruta):
    """Lee un .env sencillo (CLAVE=valor) sin dependencias externas."""
    if not os.path.exists(ruta):
        return
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


_cargar_env(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "cambiar-esta-clave-en-produccion")

    # Textos institucionales (pantalla de inicio de sesión y barra lateral)
    INSTITUCION = os.environ.get("INSTITUCION", "Universidad Iberoamericana Ciudad de México")
    AREA = os.environ.get("AREA", "Coordinación de Electrónica")

    # Dirección pública del sitio, para los enlaces de los correos
    # (ej. https://guias.ibero.mx). Si se deja vacía se usa la de la petición.
    URL_BASE = os.environ.get("URL_BASE", "").rstrip("/")

    # Correo saliente (recuperación de contraseña). Vacío = solo se registra en el log.
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USUARIO = os.environ.get("SMTP_USUARIO", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_REMITENTE = os.environ.get("SMTP_REMITENTE", "Guías de Estudio <no-responder@localhost>")
    SMTP_TLS = os.environ.get("SMTP_TLS", "1")   # 1 = STARTTLS, ssl = SSL directo, 0 = sin cifrado

    # Recuperación de contraseña
    MINUTOS_ENLACE_RECUPERACION = int(os.environ.get("MINUTOS_ENLACE_RECUPERACION", "30"))

    # 1 si la app corre detrás de nginx/Apache/IIS (para respetar https y la IP real)
    DETRAS_DE_PROXY = os.environ.get("DETRAS_DE_PROXY", "0") == "1"

    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME", "planes_trabajo_db")

    # Duración de la sesión (también se guarda en sesiones_usuario.expira_en)
    HORAS_SESION = int(os.environ.get("HORAS_SESION", "8"))
    PERMANENT_SESSION_LIFETIME = timedelta(hours=HORAS_SESION)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SEGURA", "0") == "1"  # 1 cuando haya HTTPS
