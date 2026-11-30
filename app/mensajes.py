"""Mensajes directos uno a uno (estilo chat).

Reglas:
  * Un supervisor (permiso mensajes.iniciar: coordinador, jefe de academia,
    admin) puede escribirle a cualquier maestro cuya guía puede ver.
  * Un maestro puede escribirle a los supervisores que pueden ver alguna de
    sus guías, y responder cualquier conversación que ya exista.
La página de chat consulta /api/mensajes/<id>?despues=<ultimo> cada pocos
segundos para mostrar los mensajes nuevos sin recargar.
"""
from flask import (Blueprint, abort, flash, g, jsonify, redirect,
                   render_template, request, url_for)

from .auth import permiso_requerido, tiene_permiso
from .db import consultar, ejecutar, uno

bp = Blueprint("mensajes", __name__)

MAX_MENSAJE = 4000
NOMBRE = "CONCAT_WS(' ', u.nombre, u.apellido_paterno, u.apellido_materno)"


def contactos():
    """Personas con las que el usuario actual puede iniciar una conversación."""
    uid = g.usuario["id"]
    personas = {}
    if tiene_permiso("mensajes.iniciar"):
        for f in consultar(
            """SELECT DISTINCT d.maestro_id AS id, d.maestro AS nombre, r.nombre AS rol
                 FROM v_planes_detalle d
                 JOIN usuarios u ON u.id = d.maestro_id JOIN roles r ON r.id = u.rol_id
                WHERE d.maestro_id <> %s AND fn_puede_ver_plan(d.plan_id, %s)
                ORDER BY d.maestro""", (uid, uid)):
            personas[f["id"]] = f
    for f in consultar(
        f"""SELECT u.id, {NOMBRE} AS nombre, r.nombre AS rol
              FROM usuarios u JOIN roles r ON r.id = u.rol_id
             WHERE u.id <> %s AND u.activo = TRUE
               AND fn_tiene_permiso(u.id, 'mensajes.iniciar')
               AND r.nombre <> 'superadmin'
               AND EXISTS (SELECT 1 FROM v_planes_detalle d
                            WHERE d.maestro_id = %s AND fn_puede_ver_plan(d.plan_id, u.id))
             ORDER BY nombre""", (uid, uid)):
        personas.setdefault(f["id"], f)
    return sorted(personas.values(), key=lambda p: p["nombre"])


def _hay_conversacion(uid, otro_id):
    return uno("""SELECT 1 FROM mensajes_directos
                   WHERE (remitente_id = %s AND destinatario_id = %s)
                      OR (remitente_id = %s AND destinatario_id = %s) LIMIT 1""",
               (uid, otro_id, otro_id, uid)) is not None


def puede_escribir(otro_id):
    uid = g.usuario["id"]
    if otro_id == uid:
        return False
    return _hay_conversacion(uid, otro_id) or any(c["id"] == otro_id for c in contactos())


def conversaciones():
    uid = g.usuario["id"]
    return consultar(
        f"""SELECT t.otro_id, {NOMBRE} AS nombre, r.nombre AS rol,
                   m.texto AS ultimo_texto, m.creado_en AS ultimo_en, m.remitente_id AS ultimo_remitente,
                   (SELECT COUNT(*) FROM mensajes_directos x
                     WHERE x.remitente_id = t.otro_id AND x.destinatario_id = %s AND x.leido_en IS NULL) AS no_leidos
              FROM (SELECT IF(remitente_id = %s, destinatario_id, remitente_id) AS otro_id, MAX(id) AS ultimo_id
                      FROM mensajes_directos
                     WHERE remitente_id = %s OR destinatario_id = %s
                     GROUP BY otro_id) t
              JOIN mensajes_directos m ON m.id = t.ultimo_id
              JOIN usuarios u ON u.id = t.otro_id
              JOIN roles r ON r.id = u.rol_id
             ORDER BY m.id DESC""",
        (uid, uid, uid, uid),
    )


def mensajes_con(otro_id, despues=0):
    uid = g.usuario["id"]
    filas = consultar(
        """SELECT id, remitente_id, texto, creado_en, leido_en
             FROM mensajes_directos
            WHERE ((remitente_id = %s AND destinatario_id = %s) OR (remitente_id = %s AND destinatario_id = %s))
              AND id > %s
            ORDER BY id DESC LIMIT 200""",
        (uid, otro_id, otro_id, uid, despues),
    )
    filas.reverse()
    # Marca como leídos los que recibí
    ejecutar("""UPDATE mensajes_directos SET leido_en = NOW()
                 WHERE remitente_id = %s AND destinatario_id = %s AND leido_en IS NULL""", (otro_id, uid))
    for f in filas:
        f["mio"] = f["remitente_id"] == uid
        f["hora"] = f["creado_en"].strftime("%d/%m %H:%M")
    return filas


def enviar(otro_id, texto):
    texto = (texto or "").strip()
    if not texto:
        return None, "Escribe un mensaje."
    if len(texto) > MAX_MENSAJE:
        return None, f"El mensaje no puede pasar de {MAX_MENSAJE} caracteres."
    if not puede_escribir(otro_id):
        return None, "No puedes enviarle mensajes a esta persona."
    mid, _ = ejecutar("INSERT INTO mensajes_directos (remitente_id, destinatario_id, texto) VALUES (%s, %s, %s)",
                      (g.usuario["id"], otro_id, texto))
    return mid, None


def no_leidos():
    if not g.get("usuario") or not tiene_permiso("mensajes.usar"):
        return 0
    return uno("SELECT COUNT(*) AS n FROM mensajes_directos WHERE destinatario_id = %s AND leido_en IS NULL",
               (g.usuario["id"],))["n"]


def _persona(otro_id):
    p = uno(f"""SELECT u.id, {NOMBRE} AS nombre, u.email, u.clave_profesor, r.nombre AS rol
                  FROM usuarios u JOIN roles r ON r.id = u.rol_id WHERE u.id = %s""", (otro_id,))
    if not p:
        abort(404)
    return p


# ------------------------------------------------------------------
# Páginas
# ------------------------------------------------------------------
@bp.route("/mensajes")
@permiso_requerido("mensajes.usar")
def bandeja():
    return render_template("mensajes/chat.html", conversaciones=conversaciones(), contactos=contactos(),
                           otro=None, mensajes=[], puede=False)


@bp.route("/mensajes/<int:otro_id>", methods=["GET", "POST"])
@permiso_requerido("mensajes.usar")
def chat(otro_id):
    otro = _persona(otro_id)
    if request.method == "POST":  # respaldo sin JavaScript
        _, error = enviar(otro_id, request.form.get("texto"))
        if error:
            flash(error, "error")
        return redirect(url_for("mensajes.chat", otro_id=otro_id))
    puede = puede_escribir(otro_id)
    if not puede and not _hay_conversacion(g.usuario["id"], otro_id):
        abort(403)
    guias = consultar("""SELECT d.plan_id, d.materia, d.periodo, d.estado FROM v_planes_detalle d
                          WHERE d.maestro_id = %s AND fn_puede_ver_plan(d.plan_id, %s)
                          ORDER BY d.periodo_inicio DESC LIMIT 5""", (otro_id, g.usuario["id"]))
    return render_template("mensajes/chat.html", conversaciones=conversaciones(), contactos=contactos(),
                           otro=otro, mensajes=mensajes_con(otro_id), puede=puede, guias=guias)


# ------------------------------------------------------------------
# API
# ------------------------------------------------------------------
@bp.get("/api/mensajes/no-leidos")
@permiso_requerido("mensajes.usar")
def api_no_leidos():
    return jsonify(total=no_leidos())


@bp.get("/api/mensajes/conversaciones")
@permiso_requerido("mensajes.usar")
def api_conversaciones():
    return jsonify(conversaciones())


@bp.get("/api/mensajes/contactos")
@permiso_requerido("mensajes.usar")
def api_contactos():
    return jsonify(contactos())


@bp.get("/api/mensajes/<int:otro_id>")
@permiso_requerido("mensajes.usar")
def api_mensajes(otro_id):
    if not (_hay_conversacion(g.usuario["id"], otro_id) or puede_escribir(otro_id)):
        return jsonify(error="No tienes acceso a esta conversación"), 403
    return jsonify(mensajes_con(otro_id, request.args.get("despues", 0, type=int)))


@bp.post("/api/mensajes/<int:otro_id>")
@permiso_requerido("mensajes.usar")
def api_enviar(otro_id):
    mid, error = enviar(otro_id, (request.get_json(silent=True) or {}).get("texto"))
    if error:
        return jsonify(error=error), 400
    return jsonify(ok=True, id=mid), 201
