"""CRUD de catálogos y administración.

Cada tabla se describe UNA vez en ENTIDADES (campos, permisos, consulta de
lista) y a partir de esa descripción se generan:

  Páginas HTML                         API JSON
  GET  /admin/<entidad>          lista  GET    /api/<entidad>
  GET  /admin/<entidad>/nuevo    form   POST   /api/<entidad>          (INSERT)
  POST /admin/<entidad>/nuevo    INSERT GET    /api/<entidad>/<llave>
  GET  /admin/<entidad>/<llave>  form   PUT    /api/<entidad>/<llave>  (UPDATE)
  POST /admin/<entidad>/<llave>  UPDATE DELETE /api/<entidad>/<llave>  (DELETE)

<llave> es el id, o "a,b" en tablas con llave compuesta
(p. ej. materias_carreras -> "materia_id,carrera_id").
"""
import json
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

import pymysql
from flask import (Blueprint, abort, flash, g, jsonify, redirect,
                   render_template, request, url_for)

from . import esquema
from .auth import hash_password, permiso_requerido, tiene_permiso, validar_password_nueva
from .db import auditar, consultar, get_db, mensaje_error, transaccion, uno

bp = Blueprint("catalogos", __name__)

CONTENIDO_INICIAL = json.dumps(esquema.contenido_vacio())


@dataclass
class Campo:
    nombre: str
    etiqueta: str
    tipo: str = "texto"        # texto, textarea, entero, decimal, fecha, bool, email, password, select
    requerido: bool = False
    maximo: int | None = None  # longitud máxima (texto) o valor máximo (números)
    minimo: int | None = None
    opciones_sql: str | None = None  # SELECT id AS valor, ... AS texto
    defecto: object = None
    solo_crear: bool = False   # no se puede cambiar al editar (llaves compuestas)
    ayuda: str = ""


@dataclass
class Entidad:
    titulo: str
    singular: str
    tabla: str
    permiso: str
    campos: list
    sql_lista: str
    columnas: list               # [(clave, etiqueta)] que se muestran en la tabla
    pk: list = field(default_factory=lambda: ["id"])
    auto_crear: dict = field(default_factory=dict)  # columnas llenadas por el sistema
    descripcion: str = ""


def _opciones_usuarios(filtro_rol=None):
    filtro = f"WHERE r.nombre = '{filtro_rol}'" if filtro_rol else ""
    return (f"""SELECT u.id AS valor,
                       CONCAT(CONCAT_WS(' ', u.nombre, u.apellido_paterno, u.apellido_materno),
                              ' (', u.email, ')') AS texto
                  FROM usuarios u JOIN roles r ON r.id = u.rol_id {filtro}
                 ORDER BY u.nombre, u.apellido_paterno""")


OPC_COORDINACIONES = "SELECT id AS valor, CONCAT(clave, ' - ', nombre) AS texto FROM coordinaciones ORDER BY nombre"
OPC_CARRERAS = "SELECT id AS valor, CONCAT(clave, ' - ', nombre) AS texto FROM carreras ORDER BY nombre"
OPC_MATERIAS = "SELECT id AS valor, CONCAT(clave, ' - ', nombre) AS texto FROM materias ORDER BY nombre"
OPC_PERIODOS = "SELECT id AS valor, nombre AS texto FROM periodos ORDER BY fecha_inicio DESC"
OPC_GRUPOS = """SELECT g.id AS valor, CONCAT(m.nombre, ' · ', p.nombre, ' · Grupo ', g.nombre_grupo) AS texto
                  FROM grupos g JOIN materias m ON m.id = g.materia_id JOIN periodos p ON p.id = g.periodo_id
                 ORDER BY p.fecha_inicio DESC, m.nombre, g.nombre_grupo"""
OPC_ROLES = "SELECT id AS valor, nombre AS texto FROM roles ORDER BY id"
OPC_ACADEMIAS = "SELECT id AS valor, CONCAT(clave, ' - ', nombre) AS texto FROM academias ORDER BY nombre"

ENTIDADES = {
    "usuarios": Entidad(
        titulo="Usuarios", singular="usuario", tabla="usuarios",
        permiso="superadmin.gestionar_usuarios",
        campos=[
            Campo("nombre", "Nombre(s)", requerido=True, maximo=100),
            Campo("apellido_paterno", "Apellido paterno", requerido=True, maximo=100),
            Campo("apellido_materno", "Apellido materno", maximo=100),
            Campo("clave_profesor", "Clave de profesor", maximo=30,
                  ayuda="Aparece fija en las guías de estudio del maestro."),
            Campo("email", "Correo", tipo="email", requerido=True, maximo=150),
            Campo("password", "Contraseña", tipo="password",
                  ayuda="Mínimo 8 caracteres, con letras y números. Al editar, déjala vacía para no cambiarla."),
            Campo("rol_id", "Rol", tipo="select", requerido=True, opciones_sql=OPC_ROLES),
            Campo("activo", "Activo", tipo="bool", defecto=True),
        ],
        sql_lista="""SELECT u.id, CONCAT_WS(' ', u.nombre, u.apellido_paterno, u.apellido_materno) AS nombre,
                            u.clave_profesor, u.email, r.nombre AS rol, u.activo, u.ultimo_login
                       FROM usuarios u JOIN roles r ON r.id = u.rol_id ORDER BY u.nombre""",
        columnas=[("nombre", "Nombre"), ("clave_profesor", "Clave"), ("email", "Correo"), ("rol", "Rol"),
                  ("activo", "Activo"), ("ultimo_login", "Último acceso")],
    ),
    "coordinaciones": Entidad(
        titulo="Coordinaciones", singular="coordinación", tabla="coordinaciones",
        permiso="superadmin.gestionar_catalogos",
        campos=[
            Campo("clave", "Clave", requerido=True, maximo=50),
            Campo("nombre", "Nombre", requerido=True, maximo=150),
            Campo("activa", "Activa", tipo="bool", defecto=True),
        ],
        sql_lista="SELECT id, clave, nombre, activa FROM coordinaciones ORDER BY nombre",
        columnas=[("clave", "Clave"), ("nombre", "Nombre"), ("activa", "Activa")],
    ),
    "coordinadores": Entidad(
        titulo="Coordinadores por coordinación", singular="asignación de coordinador",
        tabla="coordinadores_coordinaciones", permiso="superadmin.gestionar_usuarios",
        pk=["usuario_id", "coordinacion_id"],
        campos=[
            Campo("usuario_id", "Coordinador", tipo="select", requerido=True, solo_crear=True,
                  opciones_sql=_opciones_usuarios("coordinador")),
            Campo("coordinacion_id", "Coordinación", tipo="select", requerido=True, solo_crear=True,
                  opciones_sql=OPC_COORDINACIONES),
            Campo("activo", "Activo", tipo="bool", defecto=True),
        ],
        auto_crear={"asignado_por": "usuario_actual"},
        sql_lista="""SELECT cc.usuario_id, cc.coordinacion_id,
                            CONCAT_WS(' ', u.nombre, u.apellido_paterno, u.apellido_materno) AS coordinador,
                            co.nombre AS coordinacion, cc.activo
                       FROM coordinadores_coordinaciones cc
                       JOIN usuarios u ON u.id = cc.usuario_id
                       JOIN coordinaciones co ON co.id = cc.coordinacion_id
                      ORDER BY co.nombre, coordinador""",
        columnas=[("coordinador", "Coordinador"), ("coordinacion", "Coordinación"), ("activo", "Activo")],
        descripcion="Solo aparecen usuarios con rol coordinador.",
    ),
    "academias": Entidad(
        titulo="Academias", singular="academia", tabla="academias",
        permiso="superadmin.gestionar_catalogos",
        campos=[
            Campo("clave", "Clave", requerido=True, maximo=50),
            Campo("nombre", "Nombre", requerido=True, maximo=150),
            Campo("activa", "Activa", tipo="bool", defecto=True),
        ],
        sql_lista="""SELECT a.id, a.clave, a.nombre, a.activa,
                            (SELECT COUNT(*) FROM materias m WHERE m.academia_id = a.id) AS materias
                       FROM academias a ORDER BY a.nombre""",
        columnas=[("clave", "Clave"), ("nombre", "Nombre"), ("materias", "Materias"), ("activa", "Activa")],
        descripcion="Áreas de conocimiento (Ciencias Básicas, Humanidades…). El jefe de academia ve las guías de sus materias.",
    ),
    "jefes-academia": Entidad(
        titulo="Jefes de academia", singular="asignación de jefe de academia",
        tabla="jefes_academia", permiso="superadmin.gestionar_usuarios",
        pk=["usuario_id", "academia_id"],
        campos=[
            Campo("usuario_id", "Jefe de academia", tipo="select", requerido=True, solo_crear=True,
                  opciones_sql=_opciones_usuarios("jefe_academia")),
            Campo("academia_id", "Academia", tipo="select", requerido=True, solo_crear=True,
                  opciones_sql=OPC_ACADEMIAS),
            Campo("activo", "Activo", tipo="bool", defecto=True),
        ],
        auto_crear={"asignado_por": "usuario_actual"},
        sql_lista="""SELECT ja.usuario_id, ja.academia_id,
                            CONCAT_WS(' ', u.nombre, u.apellido_paterno, u.apellido_materno) AS jefe,
                            a.nombre AS academia, ja.activo
                       FROM jefes_academia ja
                       JOIN usuarios u ON u.id = ja.usuario_id
                       JOIN academias a ON a.id = ja.academia_id
                      ORDER BY a.nombre, jefe""",
        columnas=[("jefe", "Jefe de academia"), ("academia", "Academia"), ("activo", "Activo")],
        descripcion="Solo aparecen usuarios con rol jefe_academia.",
    ),
    "carreras": Entidad(
        titulo="Carreras", singular="carrera", tabla="carreras",
        permiso="superadmin.gestionar_catalogos",
        campos=[
            Campo("clave", "Clave", requerido=True, maximo=50),
            Campo("nombre", "Nombre", requerido=True, maximo=150),
            Campo("coordinacion_id", "Coordinación", tipo="select", requerido=True,
                  opciones_sql=OPC_COORDINACIONES),
            Campo("activa", "Activa", tipo="bool", defecto=True),
        ],
        sql_lista="""SELECT c.id, c.clave, c.nombre, co.nombre AS coordinacion, c.activa
                       FROM carreras c JOIN coordinaciones co ON co.id = c.coordinacion_id
                      ORDER BY c.nombre""",
        columnas=[("clave", "Clave"), ("nombre", "Nombre"), ("coordinacion", "Coordinación"),
                  ("activa", "Activa")],
    ),
    "materias": Entidad(
        titulo="Materias", singular="materia", tabla="materias",
        permiso="superadmin.gestionar_catalogos",
        campos=[
            Campo("clave", "Clave", requerido=True, maximo=50),
            Campo("nombre", "Nombre", requerido=True, maximo=150),
            Campo("descripcion", "Descripción", tipo="textarea", maximo=5000),
            Campo("coordinacion_id", "Coordinación a cargo", tipo="select", requerido=True,
                  opciones_sql=OPC_COORDINACIONES,
                  ayuda="Esta coordinación puede cerrar y reabrir las guías de la materia."),
            Campo("academia_id", "Academia", tipo="select", opciones_sql=OPC_ACADEMIAS),
            Campo("creditos", "Créditos", tipo="decimal", minimo=0, maximo=999),
            Campo("horas_teoria", "Horas teoría", tipo="entero", minimo=0, maximo=65535),
            Campo("horas_practica", "Horas práctica", tipo="entero", minimo=0, maximo=65535),
            Campo("activa", "Activa", tipo="bool", defecto=True),
        ],
        sql_lista="""SELECT m.id, m.clave, m.nombre, co.nombre AS coordinacion, a.nombre AS academia,
                            m.creditos, m.horas_teoria, m.horas_practica, m.activa
                       FROM materias m JOIN coordinaciones co ON co.id = m.coordinacion_id
                       LEFT JOIN academias a ON a.id = m.academia_id
                      ORDER BY m.nombre""",
        columnas=[("clave", "Clave"), ("nombre", "Nombre"), ("coordinacion", "Coordinación"),
                  ("academia", "Academia"),
                  ("creditos", "Créditos"), ("horas_teoria", "H. teoría"),
                  ("horas_practica", "H. práctica"), ("activa", "Activa")],
    ),
    "plan-estudios": Entidad(
        titulo="Plan de estudios (materias por carrera)", singular="materia en carrera",
        tabla="materias_carreras", permiso="superadmin.gestionar_catalogos",
        pk=["materia_id", "carrera_id"],
        campos=[
            Campo("materia_id", "Materia", tipo="select", requerido=True, solo_crear=True,
                  opciones_sql=OPC_MATERIAS),
            Campo("carrera_id", "Carrera", tipo="select", requerido=True, solo_crear=True,
                  opciones_sql=OPC_CARRERAS),
            Campo("semestre_ideal", "Semestre ideal", tipo="entero", minimo=1, maximo=12),
        ],
        sql_lista="""SELECT mc.materia_id, mc.carrera_id, m.nombre AS materia, c.nombre AS carrera,
                            mc.semestre_ideal
                       FROM materias_carreras mc
                       JOIN materias m ON m.id = mc.materia_id
                       JOIN carreras c ON c.id = mc.carrera_id
                      ORDER BY c.nombre, mc.semestre_ideal, m.nombre""",
        columnas=[("carrera", "Carrera"), ("semestre_ideal", "Semestre"), ("materia", "Materia")],
    ),
    "seriacion": Entidad(
        titulo="Seriación de materias", singular="requisito", tabla="materias_seriacion",
        permiso="superadmin.gestionar_catalogos",
        pk=["materia_id", "requisito_id"],
        campos=[
            Campo("materia_id", "Materia", tipo="select", requerido=True, solo_crear=True,
                  opciones_sql=OPC_MATERIAS),
            Campo("requisito_id", "Requisito (prerrequisito)", tipo="select", requerido=True,
                  solo_crear=True, opciones_sql=OPC_MATERIAS),
        ],
        sql_lista="""SELECT s.materia_id, s.requisito_id, m.nombre AS materia, r.nombre AS requisito
                       FROM materias_seriacion s
                       JOIN materias m ON m.id = s.materia_id
                       JOIN materias r ON r.id = s.requisito_id
                      ORDER BY m.nombre, r.nombre""",
        columnas=[("materia", "Materia"), ("requisito", "Requiere")],
        descripcion="Los maestros pueden consultar (sin editar) las guías de toda la cadena de seriación de sus materias: todas las anteriores y todas las posteriores.",
    ),
    "periodos": Entidad(
        titulo="Periodos", singular="periodo", tabla="periodos",
        permiso="superadmin.gestionar_catalogos",
        campos=[
            Campo("nombre", "Nombre", requerido=True, maximo=100),
            Campo("fecha_inicio", "Fecha de inicio", tipo="fecha", requerido=True),
            Campo("fecha_fin", "Fecha de fin", tipo="fecha", requerido=True),
            Campo("activo", "Activo", tipo="bool", defecto=True),
        ],
        sql_lista="SELECT id, nombre, fecha_inicio, fecha_fin, activo FROM periodos ORDER BY fecha_inicio DESC",
        columnas=[("nombre", "Nombre"), ("fecha_inicio", "Inicio"), ("fecha_fin", "Fin"), ("activo", "Activo")],
    ),
    "grupos": Entidad(
        titulo="Grupos", singular="grupo", tabla="grupos",
        permiso="superadmin.gestionar_catalogos",
        campos=[
            Campo("materia_id", "Materia", tipo="select", requerido=True, opciones_sql=OPC_MATERIAS),
            Campo("periodo_id", "Periodo", tipo="select", requerido=True, opciones_sql=OPC_PERIODOS),
            Campo("nombre_grupo", "Grupo", requerido=True, maximo=50),
            Campo("activo", "Activo", tipo="bool", defecto=True),
        ],
        sql_lista="""SELECT g.id, m.nombre AS materia, p.nombre AS periodo, g.nombre_grupo, g.activo
                       FROM grupos g JOIN materias m ON m.id = g.materia_id
                       JOIN periodos p ON p.id = g.periodo_id
                      ORDER BY p.fecha_inicio DESC, m.nombre, g.nombre_grupo""",
        columnas=[("materia", "Materia"), ("periodo", "Periodo"), ("nombre_grupo", "Grupo"),
                  ("activo", "Activo")],
    ),
    "asignaciones": Entidad(
        titulo="Asignaciones docentes", singular="asignación", tabla="asignaciones_docentes",
        permiso="admin.gestionar_asignaciones",
        campos=[
            Campo("usuario_id", "Docente", tipo="select", requerido=True, opciones_sql=_opciones_usuarios()),
            Campo("grupo_id", "Grupo", tipo="select", requerido=True, opciones_sql=OPC_GRUPOS),
            Campo("activo", "Activa", tipo="bool", defecto=True),
        ],
        auto_crear={"asignado_por": "usuario_actual"},
        sql_lista="""SELECT ad.id, CONCAT_WS(' ', u.nombre, u.apellido_paterno, u.apellido_materno) AS docente,
                            m.nombre AS materia, p.nombre AS periodo, g.nombre_grupo AS grupo,
                            pt.id AS plan_id, pt.estado, ad.activo
                       FROM asignaciones_docentes ad
                       JOIN usuarios u ON u.id = ad.usuario_id
                       JOIN grupos g ON g.id = ad.grupo_id
                       JOIN materias m ON m.id = g.materia_id
                       JOIN periodos p ON p.id = g.periodo_id
                       LEFT JOIN planes_trabajo pt ON pt.asignacion_docente_id = ad.id
                      ORDER BY p.fecha_inicio DESC, m.nombre, g.nombre_grupo""",
        columnas=[("docente", "Docente"), ("materia", "Materia"), ("periodo", "Periodo"),
                  ("grupo", "Grupo"), ("estado", "Guía"), ("activo", "Activa")],
        descripcion="Al crear una asignación se crea automáticamente la guía de estudio del maestro (sin iniciar).",
    ),
}


# ------------------------------------------------------------------
# Conversión y validación de valores
# ------------------------------------------------------------------
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _convertir(campo, crudo, errores):
    if campo.tipo == "bool":
        if isinstance(crudo, bool):
            return crudo
        return str(crudo).lower() in ("1", "true", "on", "si", "sí")
    texto = "" if crudo is None else str(crudo).strip()
    if texto == "":
        if campo.requerido:
            errores.append(f"{campo.etiqueta} es obligatorio.")
        return None
    try:
        if campo.tipo == "entero":
            valor = int(texto)
        elif campo.tipo == "select":
            valor = int(texto)
        elif campo.tipo == "decimal":
            valor = Decimal(texto)
        elif campo.tipo == "fecha":
            valor = date.fromisoformat(texto)
        else:
            valor = texto
    except (ValueError, InvalidOperation):
        errores.append(f"{campo.etiqueta} no tiene un formato válido.")
        return None
    if campo.tipo in ("entero", "decimal"):
        if campo.minimo is not None and valor < campo.minimo:
            errores.append(f"{campo.etiqueta} debe ser al menos {campo.minimo}.")
        if campo.maximo is not None and valor > campo.maximo:
            errores.append(f"{campo.etiqueta} debe ser como máximo {campo.maximo}.")
    elif campo.maximo and isinstance(valor, str) and len(valor) > campo.maximo:
        errores.append(f"{campo.etiqueta} admite máximo {campo.maximo} caracteres.")
    if campo.tipo == "email":
        valor = valor.lower()
        if not EMAIL_RE.match(valor):
            errores.append(f"{campo.etiqueta} no es un correo válido.")
    return valor


def leer_datos(entidad, fuente, es_nuevo):
    """Convierte lo que llega del formulario o del JSON en {columna: valor}."""
    datos, errores = {}, []
    for campo in entidad.campos:
        if campo.solo_crear and not es_nuevo:
            continue
        if campo.tipo == "bool":
            if campo.nombre in fuente:
                crudo = fuente.get(campo.nombre)
            elif fuente is request.form:  # un checkbox desmarcado no se envía
                crudo = False
            elif es_nuevo:
                crudo = campo.defecto
            else:
                continue  # en la API, si no se manda, no se cambia
        elif campo.nombre not in fuente and not es_nuevo and campo.tipo != "password":
            continue  # en la API (PUT) solo se actualiza lo que se envía
        else:
            crudo = fuente.get(campo.nombre)
        if campo.tipo == "password":
            texto = (crudo or "").strip()
            if not texto and not es_nuevo:
                continue  # al editar, vacía = no cambiar
            error = validar_password_nueva(texto, texto, fuente.get("email") or "")
            if error:
                errores.append(error)
                continue
            datos["password_hash"] = hash_password(texto)
            continue
        datos[campo.nombre] = _convertir(campo, crudo, errores)
    return datos, errores


def _validaciones_extra(entidad_clave, datos, errores):
    if entidad_clave == "periodos" and datos.get("fecha_inicio") and datos.get("fecha_fin"):
        if datos["fecha_fin"] < datos["fecha_inicio"]:
            errores.append("La fecha de fin no puede ser anterior a la de inicio.")
    if entidad_clave == "seriacion" and datos.get("materia_id") == datos.get("requisito_id"):
        errores.append("Una materia no puede ser requisito de sí misma.")


# ------------------------------------------------------------------
# Operaciones de base de datos
# ------------------------------------------------------------------
class ErrorCatalogo(Exception):
    pass


def obtener_entidad(clave):
    entidad = ENTIDADES.get(clave)
    if not entidad:
        abort(404)
    return entidad


def _llave(entidad, texto):
    partes = texto.split(",")
    if len(partes) != len(entidad.pk) or not all(p.isdigit() for p in partes):
        abort(404)
    return [int(p) for p in partes]


def texto_llave(entidad, fila):
    return ",".join(str(fila[c]) for c in entidad.pk)


def _where_pk(entidad):
    return " AND ".join(f"`{c}` = %s" for c in entidad.pk)


def leer_registro(entidad, llave):
    fila = uno(f"SELECT * FROM `{entidad.tabla}` WHERE {_where_pk(entidad)}", llave)
    if not fila:
        abort(404)
    fila.pop("password_hash", None)  # nunca se envía el hash
    return fila


def crear_registro(clave, entidad, fuente):
    datos, errores = leer_datos(entidad, fuente, es_nuevo=True)
    _validaciones_extra(clave, datos, errores)
    if errores:
        raise ErrorCatalogo(" ".join(errores))
    for columna, origen in entidad.auto_crear.items():
        if origen == "usuario_actual":
            datos[columna] = g.usuario["id"]
    columnas = ", ".join(f"`{c}`" for c in datos)
    marcas = ", ".join(["%s"] * len(datos))
    try:
        with transaccion() as cur:
            cur.execute(f"INSERT INTO `{entidad.tabla}` ({columnas}) VALUES ({marcas})", list(datos.values()))
            nuevo_id = cur.lastrowid
            if clave == "asignaciones":
                # Cada asignación docente tiene su plan de trabajo
                cur.execute("""INSERT INTO planes_trabajo (asignacion_docente_id, periodo_id, contenido)
                               SELECT %s, g.periodo_id, %s FROM grupos g WHERE g.id = %s""",
                            (nuevo_id, CONTENIDO_INICIAL, datos["grupo_id"]))
    except pymysql.MySQLError as e:
        raise ErrorCatalogo(mensaje_error(e)) from e
    llave = [nuevo_id] if entidad.pk == ["id"] else [datos[c] for c in entidad.pk]
    auditar("crear", entidad.tabla, llave[0] if len(llave) == 1 else None,
            f"Alta de {entidad.singular}", {"llave": llave, "datos": _sin_secretos(datos)})
    return llave


def actualizar_registro(clave, entidad, llave, fuente):
    anterior = leer_registro(entidad, llave)
    datos, errores = leer_datos(entidad, fuente, es_nuevo=False)
    completo = {**anterior, **datos}
    _validaciones_extra(clave, completo, errores)
    if clave == "usuarios" and llave[0] == g.usuario["id"] and datos.get("activo") is False:
        errores.append("No puedes desactivar tu propio usuario.")
    if errores:
        raise ErrorCatalogo(" ".join(errores))
    if not datos:
        return
    asignaciones = ", ".join(f"`{c}` = %s" for c in datos)
    try:
        with transaccion() as cur:
            cur.execute(f"UPDATE `{entidad.tabla}` SET {asignaciones} WHERE {_where_pk(entidad)}",
                        list(datos.values()) + list(llave))
            if clave == "usuarios" and (datos.get("activo") is False or "password_hash" in datos):
                cur.execute("UPDATE sesiones_usuario SET revocada = TRUE WHERE usuario_id = %s", (llave[0],))
    except pymysql.MySQLError as e:
        raise ErrorCatalogo(mensaje_error(e)) from e
    auditar("actualizar", entidad.tabla, llave[0] if len(llave) == 1 else None,
            f"Modificación de {entidad.singular}", {"llave": llave, "datos": _sin_secretos(datos)})


def borrar_registro(clave, entidad, llave):
    anterior = leer_registro(entidad, llave)
    if clave == "usuarios" and llave[0] == g.usuario["id"]:
        raise ErrorCatalogo("No puedes borrar tu propio usuario.")
    try:
        with transaccion() as cur:
            if clave == "usuarios":
                cur.execute("DELETE FROM sesiones_usuario WHERE usuario_id = %s", (llave[0],))
            if clave == "asignaciones":
                # Un plan sin versiones (nunca editado) se puede borrar junto con la asignación;
                # si ya tiene versiones, la FK lo impedirá (el historial es inmutable).
                cur.execute("""DELETE pt FROM planes_trabajo pt
                                WHERE pt.asignacion_docente_id = %s
                                  AND NOT EXISTS (SELECT 1 FROM versiones v WHERE v.plan_trabajo_id = pt.id)
                                  AND NOT EXISTS (SELECT 1 FROM retroalimentaciones_plan r
                                                   WHERE r.plan_trabajo_id = pt.id)""", (llave[0],))
            cur.execute(f"DELETE FROM `{entidad.tabla}` WHERE {_where_pk(entidad)}", llave)
    except pymysql.MySQLError as e:
        raise ErrorCatalogo(mensaje_error(e)) from e
    auditar("borrar", entidad.tabla, llave[0] if len(llave) == 1 else None,
            f"Baja de {entidad.singular}", {"llave": llave, "anterior": anterior})


def _sin_secretos(datos):
    return {k: ("***" if k == "password_hash" else v) for k, v in datos.items()}


def opciones_de(entidad):
    return {c.nombre: consultar(c.opciones_sql) for c in entidad.campos if c.tipo == "select"}


def _verificar_permiso(entidad):
    if not tiene_permiso(entidad.permiso):
        abort(403)


# ------------------------------------------------------------------
# Páginas HTML
# ------------------------------------------------------------------
@bp.route("/admin/<clave>")
@permiso_requerido(*{e.permiso for e in ENTIDADES.values()})
def lista(clave):
    entidad = obtener_entidad(clave)
    _verificar_permiso(entidad)
    filas = consultar(entidad.sql_lista)
    for fila in filas:
        fila["_llave"] = texto_llave(entidad, fila)
    return render_template("catalogos/lista.html", clave=clave, entidad=entidad, filas=filas)


@bp.route("/admin/<clave>/nuevo", methods=["GET", "POST"])
@permiso_requerido(*{e.permiso for e in ENTIDADES.values()})
def nuevo(clave):
    entidad = obtener_entidad(clave)
    _verificar_permiso(entidad)
    valores = {c.nombre: c.defecto for c in entidad.campos}
    valores.update(request.args.to_dict())  # permite precargar, p. ej. ?materia_id=3
    if request.method == "POST":
        valores = request.form.to_dict()
        try:
            crear_registro(clave, entidad, request.form)
            flash(f"Se registró {entidad.singular} correctamente.", "ok")
            return redirect(url_for("catalogos.lista", clave=clave))
        except ErrorCatalogo as e:
            flash(str(e), "error")
            for c in entidad.campos:  # conserva los checkbox como el usuario los dejó
                if c.tipo == "bool":
                    valores[c.nombre] = c.nombre in request.form
    return render_template("catalogos/form.html", clave=clave, entidad=entidad, valores=valores,
                           opciones=opciones_de(entidad), es_nuevo=True, llave=None)


@bp.route("/admin/<clave>/<llave>", methods=["GET", "POST"])
@permiso_requerido(*{e.permiso for e in ENTIDADES.values()})
def editar(clave, llave):
    entidad = obtener_entidad(clave)
    _verificar_permiso(entidad)
    pk = _llave(entidad, llave)
    valores = leer_registro(entidad, pk)
    if request.method == "POST":
        try:
            actualizar_registro(clave, entidad, pk, request.form)
            flash("Cambios guardados.", "ok")
            return redirect(url_for("catalogos.lista", clave=clave))
        except ErrorCatalogo as e:
            flash(str(e), "error")
            valores.update(request.form.to_dict())
            for c in entidad.campos:
                if c.tipo == "bool":
                    valores[c.nombre] = c.nombre in request.form
    return render_template("catalogos/form.html", clave=clave, entidad=entidad, valores=valores,
                           opciones=opciones_de(entidad), es_nuevo=False, llave=llave)


# ------------------------------------------------------------------
# API JSON
# ------------------------------------------------------------------
def _api_entidad(clave):
    entidad = ENTIDADES.get(clave)
    if not entidad:
        return None, (jsonify(error="Catálogo no encontrado"), 404)
    if not tiene_permiso(entidad.permiso):
        return None, (jsonify(error="No tienes permiso para esta acción"), 403)
    return entidad, None


@bp.get("/api/<clave>")
@permiso_requerido(*{e.permiso for e in ENTIDADES.values()})
def api_lista(clave):
    entidad, err = _api_entidad(clave)
    return err or jsonify(consultar(entidad.sql_lista))


@bp.post("/api/<clave>")
@permiso_requerido(*{e.permiso for e in ENTIDADES.values()})
def api_crear(clave):
    entidad, err = _api_entidad(clave)
    if err:
        return err
    try:
        llave = crear_registro(clave, entidad, request.get_json(silent=True) or {})
    except ErrorCatalogo as e:
        return jsonify(error=str(e)), 400
    return jsonify(ok=True, llave=llave), 201


@bp.get("/api/<clave>/<llave>")
@permiso_requerido(*{e.permiso for e in ENTIDADES.values()})
def api_ver(clave, llave):
    entidad, err = _api_entidad(clave)
    return err or jsonify(leer_registro(entidad, _llave(entidad, llave)))


@bp.put("/api/<clave>/<llave>")
@permiso_requerido(*{e.permiso for e in ENTIDADES.values()})
def api_actualizar(clave, llave):
    entidad, err = _api_entidad(clave)
    if err:
        return err
    try:
        actualizar_registro(clave, entidad, _llave(entidad, llave), request.get_json(silent=True) or {})
    except ErrorCatalogo as e:
        return jsonify(error=str(e)), 400
    return jsonify(ok=True)


@bp.delete("/api/<clave>/<llave>")
@permiso_requerido(*{e.permiso for e in ENTIDADES.values()})
def api_borrar(clave, llave):
    entidad, err = _api_entidad(clave)
    if err:
        return err
    try:
        borrar_registro(clave, entidad, _llave(entidad, llave))
    except ErrorCatalogo as e:
        return jsonify(error=str(e)), 409
    return jsonify(ok=True)


# ------------------------------------------------------------------
# Roles y permisos (matriz) y auditoría
# ------------------------------------------------------------------
@bp.route("/admin/roles-permisos", methods=["GET", "POST"])
@permiso_requerido("superadmin.gestionar_permisos")
def roles_permisos():
    roles = consultar("SELECT id, nombre, descripcion FROM roles ORDER BY id")
    permisos = consultar("SELECT id, clave, descripcion FROM permisos ORDER BY clave")
    if request.method == "POST":
        marcados = {tuple(map(int, v.split("-"))) for v in request.form.getlist("rp")
                    if re.fullmatch(r"\d+-\d+", v)}
        propio = uno("SELECT id FROM permisos WHERE clave = 'superadmin.gestionar_permisos'")
        if (g.usuario["rol_id"], propio["id"]) not in marcados:
            flash("No puedes quitarle a tu propio rol el permiso de gestionar permisos.", "error")
        else:
            try:
                with transaccion() as cur:
                    cur.execute("DELETE FROM roles_permisos")
                    if marcados:
                        cur.executemany("INSERT INTO roles_permisos (rol_id, permiso_id) VALUES (%s, %s)",
                                        sorted(marcados))
                auditar("actualizar", "roles_permisos", None, "Matriz de permisos actualizada",
                        {"total": len(marcados)})
                flash("Permisos actualizados.", "ok")
                return redirect(url_for("catalogos.roles_permisos"))
            except pymysql.MySQLError as e:
                flash(mensaje_error(e), "error")
    actuales = {(r["rol_id"], r["permiso_id"]) for r in consultar("SELECT rol_id, permiso_id FROM roles_permisos")}
    return render_template("admin/roles_permisos.html", roles=roles, permisos=permisos, actuales=actuales)


@bp.route("/admin/auditoria")
@permiso_requerido("admin.ver_todos_planes", "superadmin.gestionar_usuarios")
def auditoria():
    accion = request.args.get("accion", "").strip()
    pagina = max(request.args.get("pagina", 1, type=int), 1)
    por_pagina = 50
    filtro, params = "", []
    if accion:
        filtro, params = "WHERE a.accion = %s", [accion]
    eventos = consultar(
        f"""SELECT a.*, CONCAT_WS(' ', u.nombre, u.apellido_paterno) AS usuario
              FROM auditoria_eventos a LEFT JOIN usuarios u ON u.id = a.usuario_id
              {filtro} ORDER BY a.id DESC LIMIT %s OFFSET %s""",
        params + [por_pagina + 1, (pagina - 1) * por_pagina],
    )
    acciones = [r["accion"] for r in consultar("SELECT DISTINCT accion FROM auditoria_eventos ORDER BY accion")]
    return render_template("admin/auditoria.html", eventos=eventos[:por_pagina], acciones=acciones,
                           accion=accion, pagina=pagina, hay_mas=len(eventos) > por_pagina)
