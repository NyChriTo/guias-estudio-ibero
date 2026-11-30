"""Inicio/cierre de sesión, carga del usuario actual y control de permisos.

- La contraseña se valida con bcrypt contra usuarios.password_hash.
- Cada inicio de sesión crea un renglón en sesiones_usuario. En la cookie
  (firmada por Flask) solo viaja el id de la sesión y un token aleatorio;
  en la base se guarda el hash SHA-256 del token, nunca el token.
- Cerrar sesión marca la sesión como revocada.
"""
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta
from functools import wraps

import bcrypt
from flask import (Blueprint, abort, current_app, flash, g, jsonify, redirect,
                   render_template, request, session, url_for)

from .db import auditar, consultar, ejecutar, uno

bp = Blueprint("auth", __name__)

NOMBRES_ROL = {
    "maestro": "Maestro",
    "coordinador": "Coordinador",
    "jefe_academia": "Jefe de academia",
    "admin": "Administrador",
    "superadmin": "Superadministrador",
}

# Hash ficticio para que el tiempo de respuesta sea igual exista o no el correo
_HASH_FICTICIO = bcrypt.hashpw(b"x", bcrypt.gensalt()).decode()


def hash_password(password):
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode()


def verificar_password(password, password_hash):
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:  # hash inválido, p. ej. 'REEMPLAZAR_CON_HASH_BCRYPT'
        return False


def validar_password_nueva(nueva, confirmar, email=""):
    """Reglas para contraseñas nuevas. Devuelve un mensaje de error o None."""
    if len(nueva) < 8:
        return "La contraseña debe tener al menos 8 caracteres."
    if len(nueva) > 128:
        return "La contraseña no puede pasar de 128 caracteres."
    if not any(c.isalpha() for c in nueva) or not any(c.isdigit() for c in nueva):
        return "La contraseña debe combinar letras y números."
    if email and nueva.lower() in (email.lower(), email.split("@")[0].lower()):
        return "La contraseña no puede ser tu correo."
    if nueva != confirmar:
        return "Las contraseñas no coinciden."
    return None


def _hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


# ------------------------------------------------------------------
# Usuario actual (se ejecuta antes de cada petición)
# ------------------------------------------------------------------
def cargar_usuario():
    g.usuario = None
    g.permisos = set()
    sid, token = session.get("sid"), session.get("tok")
    if not sid or not token:
        return
    fila = uno(
        """SELECT s.token_hash, u.id, u.nombre, u.apellido_paterno, u.apellido_materno,
                  u.email, u.rol_id, r.nombre AS rol, u.tema, u.color_personal, u.modo
             FROM sesiones_usuario s
             JOIN usuarios u ON u.id = s.usuario_id
             JOIN roles r ON r.id = u.rol_id
            WHERE s.id = %s AND s.revocada = FALSE AND s.expira_en > NOW()
              AND u.activo = TRUE""",
        (sid,),
    )
    if not fila or not hmac.compare_digest(fila.pop("token_hash"), _hash_token(token)):
        session.pop("sid", None)
        session.pop("tok", None)
        return
    fila["nombre_completo"] = " ".join(
        p for p in (fila["nombre"], fila["apellido_paterno"], fila["apellido_materno"]) if p)
    g.usuario = fila
    g.permisos = {
        r["clave"] for r in consultar(
            """SELECT p.clave FROM roles_permisos rp
                 JOIN permisos p ON p.id = rp.permiso_id
                WHERE rp.rol_id = %s""",
            (fila["rol_id"],),
        )
    }


def tiene_permiso(*claves):
    return any(c in g.get("permisos", set()) for c in claves)


def _es_api():
    return request.path.startswith("/api/")


def login_requerido(f):
    @wraps(f)
    def envoltura(*args, **kwargs):
        if g.get("usuario") is None:
            if _es_api():
                return jsonify(error="Debes iniciar sesión"), 401
            return redirect(url_for("auth.login", siguiente=request.full_path))
        return f(*args, **kwargs)
    return envoltura


def permiso_requerido(*claves):
    """Permite el acceso si el usuario tiene AL MENOS uno de los permisos."""
    def decorador(f):
        @wraps(f)
        @login_requerido
        def envoltura(*args, **kwargs):
            if not tiene_permiso(*claves):
                if _es_api():
                    return jsonify(error="No tienes permiso para esta acción"), 403
                abort(403)
            return f(*args, **kwargs)
        return envoltura
    return decorador


# ------------------------------------------------------------------
# Protección CSRF para formularios y peticiones fetch
# ------------------------------------------------------------------
def token_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(32)
    return session["csrf"]


def validar_csrf():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        enviado = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
        if not enviado or not hmac.compare_digest(enviado, session.get("csrf", "")):
            if _es_api():
                return jsonify(error="Token CSRF inválido; recarga la página"), 400
            abort(400, description="El formulario expiró. Recarga la página e intenta de nuevo.")
    return None


# ------------------------------------------------------------------
# Rutas
# ------------------------------------------------------------------
@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.usuario:
        return redirect(url_for("inicio"))

    siguiente = request.values.get("siguiente", "")
    if not siguiente.startswith("/") or siguiente.startswith("//"):
        siguiente = ""  # evita redirecciones a otros sitios

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        usuario = uno("""SELECT u.id, u.nombre, u.password_hash, u.activo, r.nombre AS rol
                           FROM usuarios u JOIN roles r ON r.id = u.rol_id WHERE u.email = %s""", (email,))

        valido = verificar_password(password, usuario["password_hash"] if usuario else _HASH_FICTICIO)
        if not usuario or not valido or not usuario["activo"]:
            auditar("login_fallido", "usuarios", usuario["id"] if usuario else None,
                    "Intento de inicio de sesión fallido", {"email": email}, usuario_id=None)
            flash("Correo o contraseña incorrectos.", "error")
            return render_template("login.html", email=email, siguiente=siguiente), 401

        token = secrets.token_urlsafe(32)
        sid = str(uuid.uuid4())
        expira = datetime.now() + timedelta(hours=current_app.config["HORAS_SESION"])
        ejecutar(
            """INSERT INTO sesiones_usuario (id, usuario_id, token_hash, ip_origen, user_agent, expira_en)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (sid, usuario["id"], _hash_token(token), request.remote_addr,
             request.headers.get("User-Agent"), expira),
        )
        ejecutar("UPDATE usuarios SET ultimo_login = NOW() WHERE id = %s", (usuario["id"],))
        auditar("login", "usuarios", usuario["id"], "Inicio de sesión", usuario_id=usuario["id"])

        session.clear()
        session.permanent = True
        session["sid"], session["tok"] = sid, token
        flash(f"Hola, {usuario['nombre']}. Entraste como {NOMBRES_ROL.get(usuario['rol'], usuario['rol'])}.", "ok")
        return redirect(siguiente or url_for("inicio"))

    return render_template("login.html", email="", siguiente=siguiente)


@bp.route("/logout", methods=["POST"])
def logout():
    if g.usuario:
        ejecutar("UPDATE sesiones_usuario SET revocada = TRUE WHERE id = %s", (session.get("sid"),))
        auditar("logout", "usuarios", g.usuario["id"], "Cierre de sesión")
    session.clear()
    flash("Sesión cerrada.", "ok")
    return redirect(url_for("auth.login"))


@bp.route("/perfil/password", methods=["GET", "POST"])
@login_requerido
def cambiar_password():
    if request.method == "POST":
        actual = request.form.get("actual", "")
        nueva = request.form.get("nueva", "")
        confirmar = request.form.get("confirmar", "")
        fila = uno("SELECT password_hash FROM usuarios WHERE id = %s", (g.usuario["id"],))
        error = validar_password_nueva(nueva, confirmar, g.usuario["email"])
        if not verificar_password(actual, fila["password_hash"]):
            flash("La contraseña actual no es correcta.", "error")
        elif error:
            flash(error, "error")
        else:
            ejecutar("UPDATE usuarios SET password_hash = %s WHERE id = %s",
                     (hash_password(nueva), g.usuario["id"]))
            # Cierra las demás sesiones abiertas del usuario
            ejecutar("UPDATE sesiones_usuario SET revocada = TRUE WHERE usuario_id = %s AND id <> %s",
                     (g.usuario["id"], session.get("sid")))
            auditar("cambiar_password", "usuarios", g.usuario["id"], "Cambio de contraseña")
            flash("Contraseña actualizada.", "ok")
            return redirect(url_for("inicio"))
    return render_template("password.html")
