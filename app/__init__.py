"""Aplicación web de Guías de Estudio / Planes de Trabajo (Flask + MySQL)."""
from datetime import date, datetime

from flask import Flask, g, jsonify, redirect, render_template, request, url_for

from . import apariencia, auth, ayuda, catalogos, estadisticas, foro, mensajes, planes, recuperacion
from .config import Config
from .db import cerrar_db, consultar

NOMBRES_ROL = auth.NOMBRES_ROL


def es_supervisor():
    return auth.tiene_permiso("coordinador.ver_planes_carrera", "academia.ver_planes", "admin.ver_todos_planes")


def alcance_usuario():
    """Texto con las coordinaciones / academias que supervisa el usuario."""
    uid = g.usuario["id"]
    partes = []
    if auth.tiene_permiso("admin.ver_todos_planes"):
        return ["Todas las guías de la institución"]
    if auth.tiene_permiso("coordinador.ver_planes_carrera"):
        partes += [f"Coordinación: {r['nombre']}" for r in consultar(
            """SELECT co.nombre FROM coordinadores_coordinaciones cc
                 JOIN coordinaciones co ON co.id = cc.coordinacion_id
                WHERE cc.usuario_id = %s AND cc.activo = TRUE""", (uid,))]
    if auth.tiene_permiso("academia.ver_planes"):
        partes += [f"Academia: {r['nombre']}" for r in consultar(
            """SELECT a.nombre FROM jefes_academia ja JOIN academias a ON a.id = ja.academia_id
                WHERE ja.usuario_id = %s AND ja.activo = TRUE""", (uid,))]
    return partes


def create_app(config=Config):
    app = Flask(__name__)
    app.config.from_object(config)
    if app.config.get("DETRAS_DE_PROXY"):
        # nginx/Apache/IIS: respeta X-Forwarded-For / -Proto para IP real y https
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    app.teardown_appcontext(cerrar_db)
    app.before_request(auth.cargar_usuario)
    app.before_request(auth.validar_csrf)

    for modulo in (auth, recuperacion, apariencia, ayuda, planes, mensajes, foro, estadisticas, catalogos):
        app.register_blueprint(modulo.bp)

    @app.context_processor
    def globales():
        usuario = g.get("usuario")
        return {
            "csrf_token": auth.token_csrf,
            "tiene_permiso": auth.tiene_permiso,
            "usuario": usuario,
            "nombre_rol": NOMBRES_ROL.get(usuario["rol"], usuario["rol"]) if usuario else "",
            "NOMBRES_ROL": NOMBRES_ROL,
            "ENTIDADES": catalogos.ENTIDADES,
            "mensajes_no_leidos": mensajes.no_leidos() if usuario else 0,
            "apariencia": apariencia.de_usuario(usuario),
            "INSTITUCION": app.config["INSTITUCION"],
            "AREA": app.config["AREA"],
        }

    @app.template_filter("fecha")
    def filtro_fecha(valor, con_hora=True):
        if isinstance(valor, str):
            try:
                valor = date.fromisoformat(valor)
            except ValueError:
                return valor
        if isinstance(valor, datetime):
            return valor.strftime("%d/%m/%Y %H:%M" if con_hora else "%d/%m/%Y")
        if isinstance(valor, date):
            return valor.strftime("%d/%m/%Y")
        return valor or ""

    @app.template_filter("iniciales")
    def iniciales(nombre):
        partes = [p for p in (nombre or "").split() if p]
        return "".join(p[0] for p in partes[:2]).upper() or "?"

    @app.route("/")
    @auth.login_requerido
    def inicio():
        uid = g.usuario["id"]
        mias = planes.planes_visibles(solo_propios=True) if auth.tiene_permiso("planes.ver_propios") else []
        # Cadena de seriación completa de cada materia que imparte
        cadenas, vistas = [], set()
        for p in mias:
            if p["materia_id"] not in vistas:
                vistas.add(p["materia_id"])
                eslabones = planes.cadena_seriacion(p["materia_id"])
                if eslabones:
                    cadenas.append({"materia": p["materia"], "eslabones": eslabones})

        supervision = None
        if es_supervisor():
            alcance = [p for p in planes.planes_visibles() if p["maestro_id"] != uid]
            conteo = {e: sum(1 for p in alcance if p["estado"] == e) for e in planes.ESTADOS}
            supervision = {
                "total": len(alcance),
                "conteo": conteo,
                "completitud": round(sum(p["completitud"] for p in alcance) / len(alcance)) if alcance else 0,
                "retro": sum(p["retro_pendientes"] for p in alcance),
                "maestros": len({p["maestro_id"] for p in alcance}),
                "seguimiento": sorted((p for p in alcance if p["estado"] != "cerrado"),
                                      key=lambda p: (p["completitud"], p["actualizado_en"]))[:8],
                "alcance": alcance_usuario(),
            }

        temas = foro.lista_temas()[:4] if auth.tiene_permiso("foro.participar") else []
        convers = mensajes.conversaciones()[:4] if auth.tiene_permiso("mensajes.usar") else []
        return render_template("inicio.html", mias=mias, cadenas=cadenas, supervision=supervision,
                               temas=temas, conversaciones=convers, estados=planes.ESTADOS,
                               categorias=foro.CATEGORIAS)

    @app.get("/api/yo")
    @auth.login_requerido
    def api_yo():
        return jsonify(usuario=g.usuario, rol=NOMBRES_ROL.get(g.usuario["rol"]), permisos=sorted(g.permisos))

    @app.get("/api/salud")
    def salud():
        consultar("SELECT 1")
        return jsonify(ok=True)

    def _error(codigo, titulo, mensaje):
        if request.path.startswith("/api/"):
            return jsonify(error=mensaje), codigo
        return render_template("error.html", codigo=codigo, titulo=titulo, mensaje=mensaje), codigo

    @app.errorhandler(400)
    def e400(e):
        return _error(400, "Solicitud inválida", getattr(e, "description", "Solicitud inválida."))

    @app.errorhandler(403)
    def e403(_e):
        return _error(403, "Sin permiso", "No tienes permiso para ver esta página.")

    @app.errorhandler(404)
    def e404(_e):
        return _error(404, "No encontrado", "La página o el registro no existe.")

    @app.errorhandler(405)
    def e405(_e):
        return _error(405, "Método no permitido", "Método HTTP no permitido para esta ruta.")

    @app.errorhandler(500)
    def e500(_e):
        return _error(500, "Error del servidor", "Ocurrió un error inesperado. Intenta de nuevo.")

    @app.route("/favicon.ico")
    def favicon():
        return redirect(url_for("static", filename="favicon.png"))

    return app
