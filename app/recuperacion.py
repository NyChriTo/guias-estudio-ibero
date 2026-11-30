"""Recuperación de contraseña ("¿Olvidaste tu contraseña?").

Flujo:
  1. /recuperar: el usuario escribe su correo. La respuesta es SIEMPRE la
     misma, exista o no la cuenta (así no se puede averiguar qué correos
     están registrados).
  2. Si la cuenta existe y está activa, se envía un enlace /recuperar/<token>.
     En la base solo se guarda el hash SHA-256 del token. El enlace caduca
     (30 min por defecto), sirve una sola vez y anula los enlaces anteriores.
  3. Al elegir la nueva contraseña se cierran todas las sesiones abiertas del
     usuario y se le avisa por correo.

Límites: 3 solicitudes por cuenta y 10 por dirección IP cada hora.
"""
import hashlib
import secrets
from datetime import datetime, timedelta

from flask import (Blueprint, abort, current_app, flash, g, jsonify, redirect,
                   render_template, request, url_for)

from . import correo
from .auth import hash_password, permiso_requerido, validar_password_nueva
from .db import auditar, ejecutar, transaccion, uno

bp = Blueprint("recuperacion", __name__)

MAX_POR_CUENTA = 3
MAX_POR_IP = 10


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _url_publica(endpoint, **valores):
    base = current_app.config.get("URL_BASE")
    if base:
        return base + url_for(endpoint, **valores)
    return url_for(endpoint, _external=True, **valores)


def crear_y_enviar_enlace(usuario, solicitado_por_admin=False):
    """Genera un enlace nuevo (anulando los anteriores) y lo envía por correo."""
    minutos = current_app.config["MINUTOS_ENLACE_RECUPERACION"]
    token = secrets.token_urlsafe(32)
    with transaccion() as cur:
        cur.execute("""UPDATE recuperaciones_password SET expira_en = NOW()
                        WHERE usuario_id = %s AND usado_en IS NULL AND expira_en > NOW()""", (usuario["id"],))
        cur.execute("""INSERT INTO recuperaciones_password (usuario_id, token_hash, expira_en, ip_origen)
                       VALUES (%s, %s, %s, %s)""",
                    (usuario["id"], _hash(token), datetime.now() + timedelta(minutes=minutos), request.remote_addr))
    enlace = _url_publica("recuperacion.restablecer", token=token)
    institucion = current_app.config["INSTITUCION"]
    origen = ("Un administrador del sistema solicitó" if solicitado_por_admin
              else "Recibimos una solicitud para")
    texto = (f"Hola, {usuario['nombre']}.\n\n"
             f"{origen} restablecer la contraseña de tu cuenta en Guías de Estudio ({institucion}).\n\n"
             f"Para elegir una contraseña nueva, abre este enlace (caduca en {minutos} minutos y sirve una sola vez):\n"
             f"{enlace}\n\n"
             "Si tú no lo pediste, ignora este correo: tu contraseña actual sigue funcionando.\n")
    html = render_template("correos/recuperar.html", usuario=usuario, enlace=enlace, minutos=minutos,
                           origen=origen, institucion=institucion)
    return correo.enviar(usuario["email"], "Restablece tu contraseña · Guías de Estudio", texto, html)


def _demasiadas_desde_ip():
    fila = uno("""SELECT COUNT(*) AS n FROM auditoria_eventos
                   WHERE accion = 'recuperar_password_solicitud' AND ip_origen = %s
                     AND creado_en > NOW() - INTERVAL 1 HOUR""", (request.remote_addr,))
    return fila["n"] >= MAX_POR_IP


def _enlace_valido(token):
    if not token or len(token) > 100:
        return None
    return uno("""SELECT r.id AS recuperacion_id, u.id, u.nombre, u.email
                    FROM recuperaciones_password r JOIN usuarios u ON u.id = r.usuario_id
                   WHERE r.token_hash = %s AND r.usado_en IS NULL AND r.expira_en > NOW()
                     AND u.activo = TRUE""", (_hash(token),))


# ------------------------------------------------------------------
# Páginas
# ------------------------------------------------------------------
@bp.route("/recuperar", methods=["GET", "POST"])
def solicitar():
    if g.usuario:
        return redirect(url_for("auth.cambiar_password"))
    enviado = False
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()[:150]
        if _demasiadas_desde_ip():
            flash("Se hicieron demasiadas solicitudes desde esta conexión. Intenta de nuevo en una hora.", "error")
            return render_template("recuperar.html", enviado=False, email=email), 429
        auditar("recuperar_password_solicitud", "usuarios", None, "Solicitud de recuperación",
                {"email": email}, usuario_id=None)
        usuario = uno("SELECT id, nombre, email FROM usuarios WHERE email = %s AND activo = TRUE", (email,))
        if usuario:
            recientes = uno("""SELECT COUNT(*) AS n FROM recuperaciones_password
                                WHERE usuario_id = %s AND creado_en > NOW() - INTERVAL 1 HOUR""",
                            (usuario["id"],))["n"]
            if recientes < MAX_POR_CUENTA:
                crear_y_enviar_enlace(usuario)
        enviado = True  # misma respuesta exista o no la cuenta
    return render_template("recuperar.html", enviado=enviado, email=email,
                           minutos=current_app.config["MINUTOS_ENLACE_RECUPERACION"])


@bp.route("/recuperar/<token>", methods=["GET", "POST"])
def restablecer(token):
    if g.usuario:
        return redirect(url_for("auth.cambiar_password"))
    usuario = _enlace_valido(token)
    if not usuario:
        return render_template("restablecer.html", valido=False), 410
    if request.method == "POST":
        nueva, confirmar = request.form.get("nueva", ""), request.form.get("confirmar", "")
        error = validar_password_nueva(nueva, confirmar, usuario["email"])
        if error:
            flash(error, "error")
        else:
            with transaccion() as cur:
                # Se vuelve a comprobar dentro de la transacción para que el enlace sirva una sola vez
                cur.execute("""UPDATE recuperaciones_password SET usado_en = NOW()
                                WHERE id = %s AND usado_en IS NULL AND expira_en > NOW()""",
                            (usuario["recuperacion_id"],))
                if cur.rowcount != 1:
                    return render_template("restablecer.html", valido=False), 410
                cur.execute("UPDATE usuarios SET password_hash = %s WHERE id = %s",
                            (hash_password(nueva), usuario["id"]))
                cur.execute("UPDATE sesiones_usuario SET revocada = TRUE WHERE usuario_id = %s", (usuario["id"],))
            auditar("restablecer_password", "usuarios", usuario["id"], "Contraseña restablecida con enlace",
                    usuario_id=usuario["id"])
            correo.enviar(usuario["email"], "Tu contraseña cambió · Guías de Estudio",
                          f"Hola, {usuario['nombre']}.\n\nLa contraseña de tu cuenta en Guías de Estudio se "
                          "cambió correctamente. Por seguridad, se cerraron todas tus sesiones abiertas.\n\n"
                          "Si no fuiste tú, avisa de inmediato al administrador del sistema.\n")
            flash("Listo, tu contraseña cambió. Ya puedes iniciar sesión.", "ok")
            return redirect(url_for("auth.login"))
    # Ojo: no llamar "usuario" a esta variable; la plantilla base la usa para el usuario con sesión
    return render_template("restablecer.html", valido=True, cuenta=usuario)


@bp.post("/api/usuarios/<int:usuario_id>/enviar-recuperacion")
@permiso_requerido("superadmin.gestionar_usuarios")
def api_enviar_desde_admin(usuario_id):
    usuario = uno("SELECT id, nombre, email, activo FROM usuarios WHERE id = %s", (usuario_id,))
    if not usuario:
        abort(404)
    if not usuario["activo"]:
        return jsonify(error="El usuario está desactivado."), 400
    enviado = crear_y_enviar_enlace(usuario, solicitado_por_admin=True)
    auditar("enviar_recuperacion", "usuarios", usuario_id, "Enlace de recuperación enviado por un administrador")
    if not enviado:
        return jsonify(error="No se pudo enviar el correo. Revisa la configuración SMTP del servidor."), 502
    return jsonify(ok=True, mensaje=f"Se envió el enlace a {usuario['email']}.")
