"""Guías de estudio (tabla planes_trabajo): consulta, edición en línea,
versiones, cierre/reapertura, retroalimentación y cadena de seriación.

Quién puede hacer qué lo deciden las funciones de la base de datos:
  fn_puede_ver_plan       maestro propio, cadena de seriación, coordinador, jefe de academia, admin
  fn_puede_editar_plan    solo el maestro asignado (y superadmin)
  fn_puede_gestionar_plan cerrar / reabrir (coordinación a cargo o admin)
"""
import json

import pymysql
from flask import (Blueprint, abort, flash, g, jsonify, redirect,
                   render_template, request, url_for)

from . import esquema
from .auth import login_requerido, tiene_permiso
from .db import auditar, consultar, ejecutar, get_db, mensaje_error, uno

bp = Blueprint("planes", __name__)

ESTADOS = {"pendiente": "Sin iniciar", "en_proceso": "En proceso", "cerrado": "Cerrada"}


def _cargar_json(valor):
    if valor is None:
        return {}
    return json.loads(valor) if isinstance(valor, (str, bytes)) else valor


def _texto(valor, maximo=1000):
    return "" if valor is None else str(valor).strip()[:maximo]


# ------------------------------------------------------------------
# Permisos sobre una guía
# ------------------------------------------------------------------
# Cadena de seriación completa de una materia: todas las anteriores (pos < 0),
# la materia (pos 0) y todas las posteriores (pos > 0). El límite de 30 niveles
# evita ciclos si alguien captura una seriación circular.
SQL_CADENA = """
WITH RECURSIVE
antes (materia_id, nivel) AS (
    SELECT requisito_id, 1 FROM materias_seriacion WHERE materia_id = %s
    UNION ALL
    SELECT s.requisito_id, a.nivel + 1 FROM materias_seriacion s
    JOIN antes a ON s.materia_id = a.materia_id WHERE a.nivel < 30
),
despues (materia_id, nivel) AS (
    SELECT materia_id, 1 FROM materias_seriacion WHERE requisito_id = %s
    UNION ALL
    SELECT s.materia_id, d.nivel + 1 FROM materias_seriacion s
    JOIN despues d ON s.requisito_id = d.materia_id WHERE d.nivel < 30
)
SELECT x.materia_id, x.pos, m.clave, m.nombre
  FROM (SELECT materia_id, -MIN(nivel) AS pos FROM antes GROUP BY materia_id
        UNION ALL
        SELECT materia_id, MIN(nivel) AS pos FROM despues GROUP BY materia_id
        UNION ALL
        SELECT %s, 0) x
  JOIN materias m ON m.id = x.materia_id
 ORDER BY x.pos, m.nombre"""


def cadena_seriacion(materia_id):
    """Lista ordenada de eslabones de la cadena, cada uno con las guías que el
    usuario puede ver de esa materia (la más reciente primero)."""
    eslabones = consultar(SQL_CADENA, (materia_id, materia_id, materia_id))
    if len(eslabones) <= 1:
        return []
    ids = [e["materia_id"] for e in eslabones]
    guias = consultar(
        f"""SELECT d.plan_id, d.materia_id, d.maestro, d.periodo, d.estado, d.grupo
              FROM v_planes_detalle d
             WHERE d.materia_id IN ({','.join(['%s'] * len(ids))})
               AND fn_puede_ver_plan(d.plan_id, %s)
             ORDER BY d.periodo_inicio DESC, d.maestro""",
        ids + [g.usuario["id"]],
    )
    for e in eslabones:
        e["relacion"] = "anterior" if e["pos"] < 0 else "siguiente" if e["pos"] > 0 else "actual"
        e["guias"] = [x for x in guias if x["materia_id"] == e["materia_id"]]
    return eslabones


def relacion_seriacion(materia_id, usuario_id):
    """Si la materia está en la cadena de una materia del usuario, devuelve
    {"relacion": "anterior"|"siguiente", "niveles": n, "materia": nombre}."""
    mias = {r["materia_id"] for r in consultar(
        """SELECT DISTINCT g.materia_id FROM asignaciones_docentes ad JOIN grupos g ON g.id = ad.grupo_id
            WHERE ad.usuario_id = %s AND ad.activo = TRUE""", (usuario_id,))}
    if not mias:
        return None
    candidatas = [e for e in consultar(SQL_CADENA, (materia_id, materia_id, materia_id))
                  if e["materia_id"] in mias and e["pos"] != 0]
    if not candidatas:
        return None
    e = min(candidatas, key=lambda x: abs(x["pos"]))
    # Si la materia del usuario va DESPUÉS (pos > 0), esta guía es de una materia anterior
    return {"relacion": "anterior" if e["pos"] > 0 else "siguiente", "niveles": abs(e["pos"]),
            "materia": e["nombre"]}


def obtener_plan(plan_id, con_contenido=True):
    """Devuelve la guía con banderas de permisos, o aborta con 404/403."""
    plan = uno(
        """SELECT d.*, pt.contenido, per.fecha_inicio, per.fecha_fin
             FROM v_planes_detalle d
             JOIN planes_trabajo pt ON pt.id = d.plan_id
             JOIN periodos per ON per.id = d.periodo_id
            WHERE d.plan_id = %s""",
        (plan_id,),
    )
    if not plan:
        abort(404)
    uid = g.usuario["id"]
    b = uno("""SELECT fn_puede_ver_plan(%s, %s) AS ver, fn_puede_editar_plan(%s, %s) AS editar,
                      fn_puede_gestionar_plan(%s, %s) AS gestionar""",
            (plan_id, uid) * 3)
    if not b["ver"]:
        abort(403)
    plan["es_maestro"] = plan["maestro_id"] == uid
    plan["puede_editar"] = bool(b["editar"]) and plan["estado"] != "cerrado"
    plan["puede_cerrar"] = bool(b["gestionar"]) and plan["estado"] == "en_proceso"
    plan["puede_reabrir"] = bool(b["gestionar"]) and plan["estado"] == "cerrado"
    # Retroalimentan los supervisores (no los maestros de materias seriadas)
    plan["puede_retroalimentar"] = (tiene_permiso("planes.retroalimentar") and not plan["es_maestro"])
    plan["puede_escribir"] = (tiene_permiso("mensajes.iniciar") and not plan["es_maestro"])
    plan["relacion"] = None if plan["es_maestro"] else relacion_seriacion(plan["materia_id"], uid)
    plan["contenido"] = esquema.completar(_cargar_json(plan["contenido"])) if con_contenido else None
    if con_contenido:
        plan["completitud"] = esquema.completitud(plan["contenido"])
    return plan


def planes_visibles(estado=None, periodo_id=None, texto=None, academia_id=None, solo_propios=False):
    """Guías que el usuario actual puede ver (la regla vive en fn_puede_ver_plan)."""
    uid = g.usuario["id"]
    condiciones, params = ["fn_puede_ver_plan(d.plan_id, %s)"], [uid]
    if solo_propios:
        condiciones.append("d.maestro_id = %s")
        params.append(uid)
    if estado in ESTADOS:
        condiciones.append("d.estado = %s")
        params.append(estado)
    if periodo_id:
        condiciones.append("d.periodo_id = %s")
        params.append(periodo_id)
    if academia_id:
        condiciones.append("d.academia_id = %s")
        params.append(academia_id)
    if texto:
        condiciones.append("(d.materia LIKE %s OR d.materia_clave LIKE %s OR d.maestro LIKE %s)")
        params += [f"%{texto}%"] * 3
    filas = consultar(
        f"""SELECT d.*, pt.contenido,
                   (SELECT COUNT(*) FROM retroalimentaciones_plan r
                     WHERE r.plan_trabajo_id = d.plan_id AND r.atendida = FALSE) AS retro_pendientes
              FROM v_planes_detalle d
              JOIN planes_trabajo pt ON pt.id = d.plan_id
             WHERE {' AND '.join(condiciones)}
             ORDER BY d.periodo_inicio DESC, d.materia, d.grupo""",
        params,
    )
    for f in filas:
        f["completitud"] = esquema.completitud(_cargar_json(f.pop("contenido")))
        f["es_propio"] = f["maestro_id"] == uid
    return filas


def periodos_seleccionables(actual_id=None):
    return consultar("SELECT id, nombre, fecha_inicio, fecha_fin FROM periodos "
                     "WHERE activo = TRUE OR id = %s ORDER BY fecha_inicio", (actual_id,))


# ------------------------------------------------------------------
# Operaciones (las usan tanto las páginas como la API)
# ------------------------------------------------------------------
class ErrorPlan(Exception):
    pass


def guardar_plan(plan, datos, periodo_id, comentario):
    """Valida y guarda. Devuelve (numero_version, avisos)."""
    if not plan["puede_editar"]:
        raise ErrorPlan("Solo el maestro asignado puede editar esta guía, y no debe estar cerrada.")
    try:
        periodo_id = int(periodo_id)
    except (TypeError, ValueError):
        raise ErrorPlan("Selecciona el periodo escolar.") from None
    periodo = next((p for p in periodos_seleccionables(plan["periodo_id"]) if p["id"] == periodo_id), None)
    if not periodo:
        raise ErrorPlan("El periodo seleccionado no está disponible.")
    contenido, errores, avisos = esquema.normalizar(datos, periodo)
    if errores:
        raise ErrorPlan(" ".join(errores))
    try:
        with get_db().cursor() as cur:
            cur.callproc("sp_guardar_plan", (plan["plan_id"], g.usuario["id"], periodo_id,
                                             json.dumps(contenido, ensure_ascii=False),
                                             _texto(comentario) or None, 0))
            cur.execute("SELECT @_sp_guardar_plan_5 AS version")
            return cur.fetchone()["version"], avisos
    except pymysql.MySQLError as e:
        raise ErrorPlan(mensaje_error(e)) from e


def _llamar(proc, *args):
    try:
        with get_db().cursor() as cur:
            cur.callproc(proc, args)
    except pymysql.MySQLError as e:
        raise ErrorPlan(mensaje_error(e)) from e


def cerrar_plan(plan, comentario):
    _llamar("sp_cerrar_plan", plan["plan_id"], g.usuario["id"], _texto(comentario) or None)


def reabrir_plan(plan, motivo):
    _llamar("sp_reabrir_plan", plan["plan_id"], g.usuario["id"], _texto(motivo))


def versiones_de(plan_id):
    return consultar(
        """SELECT version_id, numero_version, comentario, creado_en, modificado_por_id, modificado_por, periodo
             FROM v_historial_versiones WHERE plan_id = %s ORDER BY numero_version DESC""",
        (plan_id,),
    )


def version(plan_id, numero):
    fila = uno(
        """SELECT v.id AS version_id, v.numero_version, v.contenido, v.comentario, v.creado_en, v.periodo_id,
                  p.nombre AS periodo,
                  CONCAT_WS(' ', u.nombre, u.apellido_paterno, u.apellido_materno) AS modificado_por
             FROM versiones v JOIN usuarios u ON u.id = v.modificado_por_usuario_id
             LEFT JOIN periodos p ON p.id = v.periodo_id
            WHERE v.plan_trabajo_id = %s AND v.numero_version = %s""",
        (plan_id, numero),
    )
    if not fila:
        abort(404)
    fila["contenido"] = esquema.completar(_cargar_json(fila["contenido"]))
    return fila


def retroalimentaciones_de(plan_id):
    return consultar(
        """SELECT r.id, r.comentario, r.atendida, r.atendida_en, r.creado_en, r.autor_usuario_id,
                  v.numero_version,
                  CONCAT_WS(' ', u.nombre, u.apellido_paterno, u.apellido_materno) AS autor
             FROM retroalimentaciones_plan r
             JOIN usuarios u ON u.id = r.autor_usuario_id
             LEFT JOIN versiones v ON v.id = r.version_id
            WHERE r.plan_trabajo_id = %s
            ORDER BY r.atendida, r.creado_en DESC""",
        (plan_id,),
    )


def crear_retro(plan, comentario):
    if not plan["puede_retroalimentar"]:
        raise ErrorPlan("No tienes permiso para retroalimentar esta guía.")
    comentario = _texto(comentario, 5000)
    if not comentario:
        raise ErrorPlan("Escribe el comentario de retroalimentación.")
    ultima = uno("SELECT id FROM versiones WHERE plan_trabajo_id = %s ORDER BY numero_version DESC LIMIT 1",
                 (plan["plan_id"],))
    rid, _ = ejecutar(
        """INSERT INTO retroalimentaciones_plan (plan_trabajo_id, version_id, autor_usuario_id, comentario)
           VALUES (%s, %s, %s, %s)""",
        (plan["plan_id"], ultima["id"] if ultima else None, g.usuario["id"], comentario),
    )
    auditar("retroalimentar_plan", "planes_trabajo", plan["plan_id"], "Nueva retroalimentación",
            {"retroalimentacion_id": rid})
    return rid


def _retro_del_plan(plan, retro_id):
    retro = uno("SELECT * FROM retroalimentaciones_plan WHERE id = %s AND plan_trabajo_id = %s",
                (retro_id, plan["plan_id"]))
    if not retro:
        abort(404)
    return retro


def marcar_retro(plan, retro_id, atendida):
    retro = _retro_del_plan(plan, retro_id)
    if not (plan["es_maestro"] or retro["autor_usuario_id"] == g.usuario["id"]):
        raise ErrorPlan("Solo el maestro o el autor pueden cambiar el estado de esta retroalimentación.")
    ejecutar("""UPDATE retroalimentaciones_plan
                   SET atendida = %s, atendida_en = IF(%s, NOW(), NULL)
                 WHERE id = %s""", (atendida, atendida, retro_id))
    auditar("marcar_retroalimentacion", "retroalimentaciones_plan", retro_id,
            "Marcada como atendida" if atendida else "Marcada como pendiente")


def borrar_retro(plan, retro_id):
    retro = _retro_del_plan(plan, retro_id)
    if retro["autor_usuario_id"] != g.usuario["id"] and not tiene_permiso("admin.editar_todos_planes"):
        raise ErrorPlan("Solo el autor puede borrar su retroalimentación.")
    ejecutar("DELETE FROM retroalimentaciones_plan WHERE id = %s", (retro_id,))
    auditar("borrar_retroalimentacion", "retroalimentaciones_plan", retro_id,
            "Retroalimentación eliminada", {"plan_id": plan["plan_id"], "comentario": retro["comentario"]})


def _ctx():
    return {"estados": ESTADOS, "ESQUEMA": esquema.ESQUEMA}


# ------------------------------------------------------------------
# Páginas HTML
# ------------------------------------------------------------------
@bp.route("/guias")
@login_requerido
def lista():
    filtros = {
        "estado": request.args.get("estado", ""),
        "periodo_id": request.args.get("periodo_id", type=int),
        "academia_id": request.args.get("academia_id", type=int),
        "q": request.args.get("q", "").strip(),
        "propias": request.args.get("propias") == "1",
    }
    planes = planes_visibles(filtros["estado"], filtros["periodo_id"], filtros["q"],
                             filtros["academia_id"], filtros["propias"])
    periodos = consultar("SELECT id, nombre FROM periodos ORDER BY fecha_inicio DESC")
    academias = consultar("SELECT id, nombre FROM academias ORDER BY nombre")
    return render_template("planes/lista.html", planes=planes, periodos=periodos, academias=academias,
                           filtros=filtros, **_ctx())


@bp.route("/guias/<int:plan_id>")
@login_requerido
def ver(plan_id):
    plan = obtener_plan(plan_id)
    return render_template("planes/ver.html", plan=plan, retros=retroalimentaciones_de(plan_id),
                           versiones=versiones_de(plan_id)[:5], cadena=cadena_seriacion(plan["materia_id"]),
                           **_ctx())


@bp.route("/guias/<int:plan_id>/editar", methods=["GET", "POST"])
@login_requerido
def editar(plan_id):
    plan = obtener_plan(plan_id)
    if not plan["puede_editar"]:
        flash("Solo puedes consultar esta guía: la edita únicamente el maestro asignado mientras no esté cerrada.",
              "error")
        return redirect(url_for("planes.ver", plan_id=plan_id))

    contenido, periodo_id = plan["contenido"], plan["periodo_id"]
    desde = request.args.get("desde_version", type=int)
    if desde:
        v = version(plan_id, desde)
        contenido, periodo_id = v["contenido"], v["periodo_id"] or periodo_id
        flash(f"Se cargó el contenido de la versión {desde}. Al guardar se creará una versión nueva.", "info")

    if request.method == "POST":
        contenido = esquema.completar(esquema.desde_formulario(request.form))
        periodo_id = request.form.get("periodo_id", type=int)
        try:
            numero, avisos = guardar_plan(plan, contenido, periodo_id, request.form.get("comentario"))
            flash(f"Guía guardada (versión {numero}).", "ok")
            for a in avisos:
                flash(a, "info")
            return redirect(url_for("planes.ver", plan_id=plan_id))
        except ErrorPlan as e:
            flash(str(e), "error")

    return render_template("planes/editar.html", plan=plan, contenido=contenido, periodo_id=periodo_id,
                           periodos=periodos_seleccionables(plan["periodo_id"]),
                           cadena=cadena_seriacion(plan["materia_id"]), **_ctx())


@bp.route("/guias/<int:plan_id>/cerrar", methods=["POST"])
@login_requerido
def cerrar(plan_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    try:
        cerrar_plan(plan, request.form.get("comentario"))
        flash("Guía cerrada.", "ok")
    except ErrorPlan as e:
        flash(str(e), "error")
    return redirect(url_for("planes.ver", plan_id=plan_id))


@bp.route("/guias/<int:plan_id>/reabrir", methods=["POST"])
@login_requerido
def reabrir(plan_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    try:
        reabrir_plan(plan, request.form.get("motivo"))
        flash("Guía reabierta.", "ok")
    except ErrorPlan as e:
        flash(str(e), "error")
    return redirect(url_for("planes.ver", plan_id=plan_id))


@bp.route("/guias/<int:plan_id>/historial")
@login_requerido
def historial(plan_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    return render_template("planes/historial.html", plan=plan, versiones=versiones_de(plan_id), **_ctx())


@bp.route("/guias/<int:plan_id>/versiones/<int:numero>")
@login_requerido
def ver_version(plan_id, numero):
    plan = obtener_plan(plan_id, con_contenido=False)
    return render_template("planes/version.html", plan=plan, version=version(plan_id, numero), **_ctx())


@bp.route("/guias/<int:plan_id>/retroalimentaciones", methods=["POST"])
@login_requerido
def retro_crear(plan_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    try:
        crear_retro(plan, request.form.get("comentario"))
        flash("Retroalimentación enviada.", "ok")
    except ErrorPlan as e:
        flash(str(e), "error")
    return redirect(url_for("planes.ver", plan_id=plan_id) + "#retroalimentacion")


@bp.route("/guias/<int:plan_id>/retroalimentaciones/<int:retro_id>/atendida", methods=["POST"])
@login_requerido
def retro_marcar(plan_id, retro_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    try:
        marcar_retro(plan, retro_id, request.form.get("atendida") == "1")
    except ErrorPlan as e:
        flash(str(e), "error")
    return redirect(url_for("planes.ver", plan_id=plan_id) + "#retroalimentacion")


# Rutas anteriores (/planes/...) redirigen a las nuevas
@bp.route("/planes")
@bp.route("/planes/<int:plan_id>")
def ruta_anterior(plan_id=None):
    return redirect(url_for("planes.ver", plan_id=plan_id) if plan_id else url_for("planes.lista"))


# ------------------------------------------------------------------
# API JSON
# ------------------------------------------------------------------
def _json_error(e, codigo=400):
    return jsonify(error=str(e)), codigo


@bp.get("/api/planes")
@login_requerido
def api_lista():
    return jsonify(planes_visibles(request.args.get("estado"), request.args.get("periodo_id", type=int),
                                   request.args.get("q", "").strip(), request.args.get("academia_id", type=int),
                                   request.args.get("propias") == "1"))


@bp.get("/api/planes/<int:plan_id>")
@login_requerido
def api_ver(plan_id):
    plan = obtener_plan(plan_id)
    plan.pop("fecha_inicio", None)
    plan.pop("fecha_fin", None)
    return jsonify(plan)


@bp.get("/api/esquema")
@login_requerido
def api_esquema():
    return jsonify([{"clave": s.clave, "titulo": s.titulo, "tipo": s.tipo, "requerido": s.requerido,
                     "ayuda": s.ayuda, "instrucciones": s.instrucciones, "ejemplo": s.ejemplo,
                     "campos": [c.__dict__ for c in s.campos]} for s in esquema.ESQUEMA])


@bp.put("/api/planes/<int:plan_id>")
@login_requerido
def api_guardar(plan_id):
    """Cuerpo: {"periodo_id": 2, "contenido": {...}, "comentario": "..."}"""
    plan = obtener_plan(plan_id, con_contenido=False)
    cuerpo = request.get_json(silent=True) or {}
    try:
        numero, avisos = guardar_plan(plan, cuerpo.get("contenido"), cuerpo.get("periodo_id", plan["periodo_id"]),
                                      cuerpo.get("comentario"))
    except ErrorPlan as e:
        return _json_error(e)
    return jsonify(ok=True, numero_version=numero, avisos=avisos)


@bp.post("/api/planes/<int:plan_id>/cerrar")
@login_requerido
def api_cerrar(plan_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    try:
        cerrar_plan(plan, (request.get_json(silent=True) or {}).get("comentario"))
    except ErrorPlan as e:
        return _json_error(e)
    return jsonify(ok=True, estado="cerrado")


@bp.post("/api/planes/<int:plan_id>/reabrir")
@login_requerido
def api_reabrir(plan_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    try:
        reabrir_plan(plan, (request.get_json(silent=True) or {}).get("motivo"))
    except ErrorPlan as e:
        return _json_error(e)
    return jsonify(ok=True, estado="en_proceso")


@bp.get("/api/planes/<int:plan_id>/versiones")
@login_requerido
def api_versiones(plan_id):
    obtener_plan(plan_id, con_contenido=False)
    return jsonify(versiones_de(plan_id))


@bp.get("/api/planes/<int:plan_id>/versiones/<int:numero>")
@login_requerido
def api_version(plan_id, numero):
    obtener_plan(plan_id, con_contenido=False)
    return jsonify(version(plan_id, numero))


@bp.get("/api/planes/<int:plan_id>/seriadas")
@login_requerido
def api_seriadas(plan_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    return jsonify(cadena_seriacion(plan["materia_id"]))


@bp.get("/api/planes/<int:plan_id>/retroalimentaciones")
@login_requerido
def api_retros(plan_id):
    obtener_plan(plan_id, con_contenido=False)
    return jsonify(retroalimentaciones_de(plan_id))


@bp.post("/api/planes/<int:plan_id>/retroalimentaciones")
@login_requerido
def api_retro_crear(plan_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    try:
        rid = crear_retro(plan, (request.get_json(silent=True) or {}).get("comentario"))
    except ErrorPlan as e:
        return _json_error(e)
    return jsonify(ok=True, id=rid), 201


@bp.patch("/api/planes/<int:plan_id>/retroalimentaciones/<int:retro_id>")
@login_requerido
def api_retro_marcar(plan_id, retro_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    try:
        marcar_retro(plan, retro_id, bool((request.get_json(silent=True) or {}).get("atendida")))
    except ErrorPlan as e:
        return _json_error(e, 403)
    return jsonify(ok=True)


@bp.delete("/api/planes/<int:plan_id>/retroalimentaciones/<int:retro_id>")
@login_requerido
def api_retro_borrar(plan_id, retro_id):
    plan = obtener_plan(plan_id, con_contenido=False)
    try:
        borrar_retro(plan, retro_id)
    except ErrorPlan as e:
        return _json_error(e, 403)
    return jsonify(ok=True)
