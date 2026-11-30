"""Estadísticas y exportación automática del contenido de las guías
(permiso admin.estadisticas). Todo se calcula leyendo el JSON de cada guía
con la definición de app/esquema.py, así que si se agrega un campo al
formulario aparece también en las exportaciones.
"""
import csv
import io
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from flask import Blueprint, Response, render_template, request

from . import esquema
from .auth import permiso_requerido
from .db import consultar, uno
from .planes import ESTADOS

bp = Blueprint("estadisticas", __name__)

PALABRAS_VACIAS = set("""
a al algo ante antes como con contra cual cuando de del desde donde durante e el ella ellas ellos en entre
era es esa ese eso esta este esto estos estas fue fueron ha han hasta hay la las le les lo los mas más me mi
mis muy no nos o otra otro para pero por porque que qué se ser si sí sin sobre su sus tambien también tan te
tiene tienen todo todos tu un una unas uno unos y ya cada mediante través partir uso usar será serán deben
debe alumno alumnos alumna alumnas estudiante estudiantes clase clases tema temas unidad unidades actividad
actividades proyecto proyectos semana semanas equipo equipos realizar realiza entrega entregar trabajo
""".split())


def _cargar(valor):
    return json.loads(valor) if isinstance(valor, (str, bytes)) else (valor or {})


def metricas(c):
    return {
        "competencias": len(c["competencias"]),
        "unidades": len(c["unidades"]),
        "horas": sum(u.get("horas") or 0 for u in c["unidades"]),
        "actividades": len(c["actividades"]),
        "examenes": len(c["examenes"]),
        "proyectos": len(c["proyectos"]),
        "evaluacion_suma": sum(e.get("porcentaje") or 0 for e in c["evaluacion"]),
        "bibliografia": len(c["bibliografia"]),
        "completitud": esquema.completitud(c),
    }


def filtros_actuales():
    return {
        "periodo_id": request.args.get("periodo_id", type=int),
        "academia_id": request.args.get("academia_id", type=int),
        "coordinacion_id": request.args.get("coordinacion_id", type=int),
    }


def cargar_planes(f):
    condiciones, params = ["1 = 1"], []
    for campo in ("periodo_id", "academia_id", "coordinacion_id"):
        if f.get(campo):
            condiciones.append(f"d.{campo} = %s")
            params.append(f[campo])
    filas = consultar(
        f"""SELECT d.*, pt.contenido,
                   (SELECT COUNT(*) FROM versiones v WHERE v.plan_trabajo_id = d.plan_id) AS versiones,
                   (SELECT COUNT(*) FROM retroalimentaciones_plan r
                     WHERE r.plan_trabajo_id = d.plan_id AND r.atendida = FALSE) AS retro_pendientes,
                   (SELECT GROUP_CONCAT(c.clave ORDER BY c.clave SEPARATOR ', ')
                      FROM materias_carreras mc JOIN carreras c ON c.id = mc.carrera_id
                     WHERE mc.materia_id = d.materia_id) AS carreras
              FROM v_planes_detalle d JOIN planes_trabajo pt ON pt.id = d.plan_id
             WHERE {' AND '.join(condiciones)}
             ORDER BY d.periodo_inicio DESC, d.academia, d.materia""",
        params,
    )
    for p in filas:
        p["contenido"] = esquema.completar(_cargar(p["contenido"]))
        p["m"] = metricas(p["contenido"])
    return filas


def _normalizar_palabra(p):
    return "".join(ch for ch in unicodedata.normalize("NFD", p.lower()) if unicodedata.category(ch) != "Mn")


def palabras_frecuentes(planes, limite=24):
    """Palabras más usadas en competencias, actividades y proyectos."""
    vacias = {_normalizar_palabra(w) for w in PALABRAS_VACIAS}
    cuenta, forma = Counter(), {}
    for p in planes:
        c = p["contenido"]
        textos = list(c["competencias"])
        textos += [a.get("descripcion") or "" for a in c["actividades"]]
        textos += [(x.get("nombre") or "") + " " + (x.get("descripcion") or "") for x in c["proyectos"]]
        for t in textos:
            for w in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{4,}", t):
                clave = _normalizar_palabra(w)
                if clave not in vacias:
                    cuenta[clave] += 1
                    forma.setdefault(clave, w.lower())
    return [(forma[k], n) for k, n in cuenta.most_common(limite)]


def calcular(planes, periodo):
    total = len(planes)
    hoy = date.today()
    por_estado = Counter(p["estado"] for p in planes)

    # Avance por academia (barras apiladas)
    acad = defaultdict(Counter)
    for p in planes:
        acad[p["academia"] or "Sin academia"][p["estado"]] += 1
    por_academia = sorted(
        ({"nombre": k, "total": sum(v.values()), **{e: v.get(e, 0) for e in ESTADOS}} for k, v in acad.items()),
        key=lambda x: -x["total"])

    # Secciones llenas
    secciones = []
    for s in esquema.ESQUEMA:
        llenas = sum(1 for p in planes if esquema.seccion_llena(s, p["contenido"][s.clave]))
        secciones.append({"titulo": s.titulo, "llenas": llenas, "pct": round(100 * llenas / total) if total else 0})

    # Exámenes: por semana del periodo (o por mes) y días con más exámenes
    examenes = []
    for p in planes:
        for e in p["contenido"]["examenes"]:
            if e.get("fecha"):
                examenes.append({"fecha": date.fromisoformat(e["fecha"]), "nombre": e.get("nombre"),
                                 "materia": p["materia"], "maestro": p["maestro"], "carreras": p["carreras"],
                                 "plan_id": p["plan_id"]})
    cubetas = Counter()
    if periodo:
        inicio = periodo["fecha_inicio"]
        semanas = max(1, ((periodo["fecha_fin"] - inicio).days // 7) + 1)
        etiquetas = [f"S{i}" for i in range(1, semanas + 1)]
        for e in examenes:
            i = (e["fecha"] - inicio).days // 7 + 1
            if 1 <= i <= semanas:
                cubetas[f"S{i}"] += 1
        rangos = {f"S{i}": (inicio + timedelta(days=7 * (i - 1))).strftime("%d/%m") for i in range(1, semanas + 1)}
    else:
        meses = sorted({e["fecha"].strftime("%Y-%m") for e in examenes})
        etiquetas = meses
        for e in examenes:
            cubetas[e["fecha"].strftime("%Y-%m")] += 1
        rangos = {m: m for m in meses}
    maximo = max(cubetas.values(), default=0)
    examenes_tiempo = [{"etiqueta": k, "n": cubetas.get(k, 0), "desde": rangos.get(k, k),
                        "pct": round(100 * cubetas.get(k, 0) / maximo) if maximo else 0} for k in etiquetas]
    por_dia = defaultdict(list)
    for e in examenes:
        por_dia[e["fecha"]].append(e)
    dias_cargados = sorted(((d, l) for d, l in por_dia.items() if len(l) >= 2), key=lambda x: (-len(x[1]), x[0]))[:8]

    # Criterios de evaluación más usados
    crit = defaultdict(list)
    nombres = {}
    for p in planes:
        for e in p["contenido"]["evaluacion"]:
            clave = _normalizar_palabra(e.get("criterio") or "").strip()
            if clave:
                crit[clave].append(e.get("porcentaje") or 0)
                nombres.setdefault(clave, (e.get("criterio") or "").strip())
    criterios = sorted(({"criterio": nombres[k], "guias": len(v), "promedio": round(sum(v) / len(v))}
                        for k, v in crit.items()), key=lambda x: (-x["guias"], -x["promedio"]))[:8]
    max_crit = max((c["promedio"] for c in criterios), default=0)
    for c in criterios:
        c["pct"] = round(100 * c["promedio"] / max_crit) if max_crit else 0

    con_contenido = [p for p in planes if p["estado"] != "pendiente"]
    def prom(campo):
        return round(sum(p["m"][campo] for p in con_contenido) / len(con_contenido), 1) if con_contenido else 0

    rezagadas = sorted((p for p in planes if p["estado"] != "cerrado"),
                       key=lambda p: (p["m"]["completitud"], p["actualizado_en"]))[:10]
    for p in rezagadas:
        p["dias"] = (datetime.now() - p["actualizado_en"]).days

    evaluacion_incompleta = sum(1 for p in con_contenido if p["contenido"]["evaluacion"] and p["m"]["evaluacion_suma"] != 100)
    sin_evaluacion = sum(1 for p in con_contenido if not p["contenido"]["evaluacion"])

    return {
        "total": total,
        "por_estado": {e: por_estado.get(e, 0) for e in ESTADOS},
        "pct_estado": {e: (round(100 * por_estado.get(e, 0) / total) if total else 0) for e in ESTADOS},
        "completitud": round(sum(p["m"]["completitud"] for p in planes) / total) if total else 0,
        "examenes_total": len(examenes),
        "retro_pendientes": sum(p["retro_pendientes"] for p in planes),
        "sin_actualizar": sum(1 for p in planes if p["estado"] != "cerrado"
                              and (hoy - p["actualizado_en"].date()).days > 14),
        "por_academia": por_academia,
        "secciones": secciones,
        "examenes_tiempo": examenes_tiempo,
        "examenes_por_semana": bool(periodo),
        "dias_cargados": dias_cargados,
        "criterios": criterios,
        "palabras": palabras_frecuentes(planes),
        "promedios": {"unidades": prom("unidades"), "horas": prom("horas"), "actividades": prom("actividades"),
                      "examenes": prom("examenes"), "proyectos": prom("proyectos"), "versiones":
                      round(sum(p["versiones"] for p in con_contenido) / len(con_contenido), 1) if con_contenido else 0},
        "evaluacion_incompleta": evaluacion_incompleta,
        "sin_evaluacion": sin_evaluacion,
        "rezagadas": rezagadas,
    }


@bp.route("/estadisticas")
@permiso_requerido("admin.estadisticas")
def tablero():
    f = filtros_actuales()
    periodo = uno("SELECT * FROM periodos WHERE id = %s", (f["periodo_id"],)) if f["periodo_id"] else None
    planes = cargar_planes(f)
    return render_template(
        "estadisticas/tablero.html", e=calcular(planes, periodo), f=f, periodo=periodo, estados=ESTADOS,
        periodos=consultar("SELECT id, nombre FROM periodos ORDER BY fecha_inicio DESC"),
        academias=consultar("SELECT id, nombre FROM academias ORDER BY nombre"),
        coordinaciones=consultar("SELECT id, nombre FROM coordinaciones ORDER BY nombre"),
        args={k: v for k, v in f.items() if v},
    )


# ------------------------------------------------------------------
# Exportaciones (recolección automática de toda la información)
# ------------------------------------------------------------------
BASE = [("plan_id", "ID guía"), ("periodo", "Periodo"), ("academia", "Academia"), ("coordinacion", "Coordinación"),
        ("carreras", "Carreras"), ("materia_clave", "Clave materia"), ("materia", "Materia"), ("grupo", "Grupo"),
        ("clave_profesor", "Clave profesor"), ("maestro", "Maestro"), ("maestro_email", "Correo")]


def _csv(nombre, encabezados, renglones):
    salida = io.StringIO()
    salida.write("﻿")  # BOM para que Excel respete los acentos
    w = csv.writer(salida)
    w.writerow(encabezados)
    w.writerows(renglones)
    return Response(salida.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@bp.route("/estadisticas/exportar/<tipo>")
@permiso_requerido("admin.estadisticas")
def exportar(tipo):
    planes = cargar_planes(filtros_actuales())
    sello = datetime.now().strftime("%Y%m%d_%H%M")
    base = lambda p: [p[k] for k, _ in BASE]  # noqa: E731
    encab = [e for _, e in BASE]

    if tipo == "guias.csv":
        extra = ["Estado", "Versiones", "Completitud %", "Competencias", "Unidades", "Horas", "Actividades",
                 "Exámenes", "Proyectos", "Suma evaluación %", "Bibliografía", "Retro. pendientes",
                 "Actualizada", "Objetivo general", "Observaciones"]
        filas = [base(p) + [ESTADOS[p["estado"]], p["versiones"], p["m"]["completitud"], p["m"]["competencias"],
                            p["m"]["unidades"], p["m"]["horas"], p["m"]["actividades"], p["m"]["examenes"],
                            p["m"]["proyectos"], p["m"]["evaluacion_suma"], p["m"]["bibliografia"],
                            p["retro_pendientes"], p["actualizado_en"].strftime("%Y-%m-%d %H:%M"),
                            p["contenido"]["objetivo_general"], p["contenido"]["observaciones"]] for p in planes]
        return _csv(f"guias_{sello}.csv", encab + extra, filas)

    if tipo == "completo.json":
        datos = [{**{k: p[k] for k, _ in BASE}, "estado": p["estado"], "metricas": p["m"],
                  "actualizado_en": p["actualizado_en"].isoformat(), "contenido": p["contenido"]} for p in planes]
        return Response(json.dumps(datos, ensure_ascii=False, indent=2, default=str),
                        mimetype="application/json",
                        headers={"Content-Disposition": f'attachment; filename="guias_completo_{sello}.json"'})

    # Una sección de tipo tabla o lista: un renglón por elemento
    seccion = esquema.POR_CLAVE.get(tipo.removesuffix(".csv"))
    if not seccion or seccion.tipo == "texto" or not tipo.endswith(".csv"):
        return Response("Exportación no encontrada", status=404)
    if seccion.tipo == "lista":
        filas = [base(p) + [i, x] for p in planes for i, x in enumerate(p["contenido"][seccion.clave], 1)]
        return _csv(f"{seccion.clave}_{sello}.csv", encab + ["#", seccion.titulo], filas)
    filas = [base(p) + [i] + [r.get(c.nombre) for c in seccion.campos]
             for p in planes for i, r in enumerate(p["contenido"][seccion.clave], 1)]
    return _csv(f"{seccion.clave}_{sello}.csv", encab + ["#"] + [c.etiqueta for c in seccion.campos], filas)
