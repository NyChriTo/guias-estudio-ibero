"""Foro docente: temas por categoría, respuestas y votos de «me sirve».

  foro.participar -> ver, publicar, responder, votar; editar/borrar lo propio
  foro.moderar    -> además fijar, cerrar y borrar cualquier tema o respuesta
"""
from flask import (Blueprint, abort, flash, g, jsonify, redirect,
                   render_template, request, url_for)

from .auth import permiso_requerido, tiene_permiso
from .db import auditar, consultar, ejecutar, transaccion, uno

bp = Blueprint("foro", __name__)

CATEGORIAS = {
    "tips": "Tips y buenas prácticas",
    "feedback": "Feedback entre colegas",
    "inquietudes": "Inquietudes",
    "ideas": "Ideas de mejora",
    "general": "General",
}
AUTOR = "CONCAT_WS(' ', u.nombre, u.apellido_paterno)"


def _texto(valor, maximo):
    return (valor or "").strip()[:maximo]


def obtener_tema(tema_id):
    tema = uno(f"""SELECT t.*, {AUTOR} AS autor, r.nombre AS autor_rol
                     FROM foro_temas t JOIN usuarios u ON u.id = t.autor_usuario_id
                     JOIN roles r ON r.id = u.rol_id
                    WHERE t.id = %s""", (tema_id,))
    if not tema:
        abort(404)
    tema["es_autor"] = tema["autor_usuario_id"] == g.usuario["id"]
    tema["puede_editar"] = tema["es_autor"] or tiene_permiso("foro.moderar")
    return tema


def lista_temas(categoria=None, texto=None):
    condiciones, params = [], []
    if categoria in CATEGORIAS:
        condiciones.append("t.categoria = %s")
        params.append(categoria)
    if texto:
        condiciones.append("(t.titulo LIKE %s OR t.cuerpo LIKE %s)")
        params += [f"%{texto}%"] * 2
    where = "WHERE " + " AND ".join(condiciones) if condiciones else ""
    return consultar(
        f"""SELECT t.id, t.titulo, t.categoria, t.fijado, t.cerrado, t.creado_en, t.ultima_actividad,
                   LEFT(t.cuerpo, 220) AS extracto, {AUTOR} AS autor,
                   (SELECT COUNT(*) FROM foro_respuestas fr WHERE fr.tema_id = t.id) AS respuestas
              FROM foro_temas t JOIN usuarios u ON u.id = t.autor_usuario_id
              {where}
             ORDER BY t.fijado DESC, t.ultima_actividad DESC
             LIMIT 200""",
        params,
    )


def respuestas_de(tema_id):
    filas = consultar(
        f"""SELECT fr.*, {AUTOR} AS autor, r.nombre AS autor_rol,
                   (SELECT COUNT(*) FROM foro_votos v WHERE v.respuesta_id = fr.id) AS votos,
                   EXISTS(SELECT 1 FROM foro_votos v WHERE v.respuesta_id = fr.id AND v.usuario_id = %s) AS mi_voto
              FROM foro_respuestas fr
              JOIN usuarios u ON u.id = fr.autor_usuario_id
              JOIN roles r ON r.id = u.rol_id
             WHERE fr.tema_id = %s ORDER BY fr.creado_en""",
        (g.usuario["id"], tema_id),
    )
    for f in filas:
        f["puede_editar"] = f["autor_usuario_id"] == g.usuario["id"] or tiene_permiso("foro.moderar")
    return filas


def _validar_tema(form):
    titulo = _texto(form.get("titulo"), 200)
    cuerpo = _texto(form.get("cuerpo"), 10000)
    categoria = form.get("categoria", "general")
    errores = []
    if len(titulo) < 5:
        errores.append("El título debe tener al menos 5 caracteres.")
    if not cuerpo:
        errores.append("Escribe el contenido del tema.")
    if categoria not in CATEGORIAS:
        errores.append("Selecciona una categoría válida.")
    return {"titulo": titulo, "cuerpo": cuerpo, "categoria": categoria}, errores


def _respuesta(rid):
    r = uno("SELECT * FROM foro_respuestas WHERE id = %s", (rid,))
    if not r:
        abort(404)
    if r["autor_usuario_id"] != g.usuario["id"] and not tiene_permiso("foro.moderar"):
        abort(403)
    return r


# ------------------------------------------------------------------
# Páginas
# ------------------------------------------------------------------
@bp.route("/foro")
@permiso_requerido("foro.participar")
def lista():
    categoria = request.args.get("categoria", "")
    q = request.args.get("q", "").strip()
    return render_template("foro/lista.html", temas=lista_temas(categoria, q), categoria=categoria, q=q,
                           categorias=CATEGORIAS)


@bp.route("/foro/nuevo", methods=["GET", "POST"])
@permiso_requerido("foro.participar")
def nuevo():
    datos = {"titulo": "", "cuerpo": "", "categoria": request.args.get("categoria", "general")}
    if request.method == "POST":
        datos, errores = _validar_tema(request.form)
        if errores:
            flash(" ".join(errores), "error")
        else:
            tid, _ = ejecutar("""INSERT INTO foro_temas (autor_usuario_id, categoria, titulo, cuerpo)
                                 VALUES (%s, %s, %s, %s)""",
                              (g.usuario["id"], datos["categoria"], datos["titulo"], datos["cuerpo"]))
            auditar("crear", "foro_temas", tid, "Nuevo tema en el foro")
            flash("Tema publicado.", "ok")
            return redirect(url_for("foro.tema", tema_id=tid))
    return render_template("foro/form.html", datos=datos, categorias=CATEGORIAS, tema=None)


@bp.route("/foro/<int:tema_id>")
@permiso_requerido("foro.participar")
def tema(tema_id):
    t = obtener_tema(tema_id)
    return render_template("foro/tema.html", tema=t, respuestas=respuestas_de(tema_id), categorias=CATEGORIAS)


@bp.route("/foro/<int:tema_id>/editar", methods=["GET", "POST"])
@permiso_requerido("foro.participar")
def editar(tema_id):
    t = obtener_tema(tema_id)
    if not t["puede_editar"]:
        abort(403)
    datos = {k: t[k] for k in ("titulo", "cuerpo", "categoria")}
    if request.method == "POST":
        datos, errores = _validar_tema(request.form)
        if errores:
            flash(" ".join(errores), "error")
        else:
            ejecutar("""UPDATE foro_temas SET titulo = %s, cuerpo = %s, categoria = %s, editado_en = NOW()
                         WHERE id = %s""", (datos["titulo"], datos["cuerpo"], datos["categoria"], tema_id))
            auditar("actualizar", "foro_temas", tema_id, "Tema editado")
            flash("Tema actualizado.", "ok")
            return redirect(url_for("foro.tema", tema_id=tema_id))
    return render_template("foro/form.html", datos=datos, categorias=CATEGORIAS, tema=t)


@bp.route("/foro/<int:tema_id>/responder", methods=["POST"])
@permiso_requerido("foro.participar")
def responder(tema_id):
    t = obtener_tema(tema_id)
    cuerpo = _texto(request.form.get("cuerpo"), 10000)
    if t["cerrado"]:
        flash("Este tema está cerrado; ya no admite respuestas.", "error")
    elif not cuerpo:
        flash("Escribe tu respuesta.", "error")
    else:
        with transaccion() as cur:
            cur.execute("INSERT INTO foro_respuestas (tema_id, autor_usuario_id, cuerpo) VALUES (%s, %s, %s)",
                        (tema_id, g.usuario["id"], cuerpo))
            rid = cur.lastrowid
            cur.execute("UPDATE foro_temas SET ultima_actividad = NOW() WHERE id = %s", (tema_id,))
        return redirect(url_for("foro.tema", tema_id=tema_id) + f"#r{rid}")
    return redirect(url_for("foro.tema", tema_id=tema_id))


@bp.route("/foro/respuestas/<int:rid>/editar", methods=["POST"])
@permiso_requerido("foro.participar")
def editar_respuesta(rid):
    r = _respuesta(rid)
    cuerpo = _texto(request.form.get("cuerpo"), 10000)
    if not cuerpo:
        flash("La respuesta no puede quedar vacía.", "error")
    else:
        ejecutar("UPDATE foro_respuestas SET cuerpo = %s, editado_en = NOW() WHERE id = %s", (cuerpo, rid))
    return redirect(url_for("foro.tema", tema_id=r["tema_id"]) + f"#r{rid}")


@bp.route("/foro/<int:tema_id>/moderar", methods=["POST"])
@permiso_requerido("foro.moderar")
def moderar(tema_id):
    obtener_tema(tema_id)
    campo = request.form.get("campo")
    if campo in ("fijado", "cerrado"):
        ejecutar(f"UPDATE foro_temas SET {campo} = NOT {campo} WHERE id = %s", (tema_id,))
        auditar("moderar", "foro_temas", tema_id, f"Cambio de «{campo}»")
    return redirect(url_for("foro.tema", tema_id=tema_id))


# ------------------------------------------------------------------
# API
# ------------------------------------------------------------------
@bp.get("/api/foro/temas")
@permiso_requerido("foro.participar")
def api_temas():
    return jsonify(lista_temas(request.args.get("categoria"), request.args.get("q", "").strip()))


@bp.get("/api/foro/temas/<int:tema_id>")
@permiso_requerido("foro.participar")
def api_tema(tema_id):
    return jsonify(tema=obtener_tema(tema_id), respuestas=respuestas_de(tema_id))


@bp.delete("/api/foro/temas/<int:tema_id>")
@permiso_requerido("foro.participar")
def api_borrar_tema(tema_id):
    t = obtener_tema(tema_id)
    if not t["puede_editar"]:
        return jsonify(error="Solo el autor o un moderador pueden borrar el tema"), 403
    ejecutar("DELETE FROM foro_temas WHERE id = %s", (tema_id,))  # las respuestas se borran en cascada
    auditar("borrar", "foro_temas", tema_id, "Tema borrado", {"titulo": t["titulo"]})
    return jsonify(ok=True)


@bp.delete("/api/foro/respuestas/<int:rid>")
@permiso_requerido("foro.participar")
def api_borrar_respuesta(rid):
    r = _respuesta(rid)
    ejecutar("DELETE FROM foro_respuestas WHERE id = %s", (rid,))
    auditar("borrar", "foro_respuestas", rid, "Respuesta borrada", {"tema_id": r["tema_id"]})
    return jsonify(ok=True)


@bp.post("/api/foro/respuestas/<int:rid>/voto")
@permiso_requerido("foro.participar")
def api_votar(rid):
    if not uno("SELECT id FROM foro_respuestas WHERE id = %s", (rid,)):
        abort(404)
    _, borrados = ejecutar("DELETE FROM foro_votos WHERE respuesta_id = %s AND usuario_id = %s",
                           (rid, g.usuario["id"]))
    if not borrados:
        ejecutar("INSERT INTO foro_votos (respuesta_id, usuario_id) VALUES (%s, %s)", (rid, g.usuario["id"]))
    total = uno("SELECT COUNT(*) AS n FROM foro_votos WHERE respuesta_id = %s", (rid,))["n"]
    return jsonify(ok=True, votado=not borrados, votos=total)
