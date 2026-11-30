"""Estructura del contenido de una guía de estudio (columna JSON `contenido`).

Esta definición es la ÚNICA fuente de verdad: con ella se dibuja el
formulario, se valida lo que envía el maestro, se muestra la guía y se
calculan las estadísticas y exportaciones. Para agregar un campo nuevo
basta con agregarlo aquí.

Tipos de sección:
  texto  -> un texto largo (str)
  lista  -> lista de textos (list[str])
  tabla  -> lista de renglones (list[dict]) con los campos indicados
Tipos de campo en tablas: texto, texto_largo, entero, fecha, porcentaje
"""
from dataclasses import dataclass, field
from datetime import date

MAX_TEXTO = 5000
MAX_RENGLONES = 100


@dataclass
class CampoTabla:
    nombre: str
    etiqueta: str
    tipo: str = "texto"
    requerido: bool = False
    ancho: int = 1          # columnas que ocupa en el formulario (de 4)
    placeholder: str = ""


@dataclass
class Seccion:
    clave: str
    titulo: str
    tipo: str               # texto | lista | tabla
    ayuda: str = ""
    requerido: bool = False
    campos: list = field(default_factory=list)
    singular: str = ""      # "Agregar <singular>"
    placeholder: str = ""
    instrucciones: str = "" # guía de llenado (se muestra en el formulario y en /ayuda)
    ejemplo: str = ""


ESQUEMA = [
    Seccion("objetivo_general", "Objetivo general", "texto", requerido=True,
            ayuda="Qué logrará el alumno al terminar el curso.",
            placeholder="Al finalizar el curso, el alumno será capaz de…"),
    Seccion("competencias", "Competencias a desarrollar", "lista", singular="competencia",
            placeholder="Ej. Diseña algoritmos para resolver problemas de ingeniería"),
    Seccion("unidades", "Unidades temáticas", "tabla", singular="unidad", campos=[
        CampoTabla("nombre", "Unidad", requerido=True, ancho=3, placeholder="Nombre de la unidad"),
        CampoTabla("horas", "Horas", "entero"),
        CampoTabla("temas", "Temas", "texto_largo", ancho=4, placeholder="Temas y subtemas"),
    ]),
    Seccion("actividades", "Actividades planeadas", "tabla", singular="actividad",
            ayuda="Prácticas, tareas, exposiciones, visitas… con su fecha aproximada.", campos=[
        CampoTabla("descripcion", "Actividad", "texto_largo", requerido=True, ancho=4),
        CampoTabla("fecha", "Fecha", "fecha", ancho=2),
        CampoTabla("unidad", "Unidad", ancho=2, placeholder="Ej. Unidad 2"),
    ]),
    Seccion("examenes", "Fechas de exámenes", "tabla", singular="examen", campos=[
        CampoTabla("nombre", "Examen", requerido=True, ancho=2, placeholder="Ej. Primer parcial"),
        CampoTabla("fecha", "Fecha", "fecha", ancho=2),
        CampoTabla("temas", "Temas que evalúa", "texto_largo", ancho=4),
    ]),
    Seccion("proyectos", "Proyectos", "tabla", singular="proyecto", campos=[
        CampoTabla("nombre", "Proyecto", requerido=True, ancho=2),
        CampoTabla("fecha_entrega", "Entrega", "fecha", ancho=2),
        CampoTabla("descripcion", "Descripción", "texto_largo", ancho=4),
    ]),
    Seccion("evaluacion", "Criterios de evaluación", "tabla", singular="criterio",
            ayuda="La suma de porcentajes debe ser 100 %.", campos=[
        CampoTabla("criterio", "Criterio", requerido=True, ancho=3, placeholder="Ej. Exámenes parciales"),
        CampoTabla("porcentaje", "%", "porcentaje"),
    ]),
    Seccion("bibliografia", "Bibliografía", "lista", singular="referencia",
            placeholder="Autor, título, editorial, año"),
    Seccion("observaciones", "Observaciones", "texto",
            ayuda="Perfil esperado del alumno, recomendaciones para el siguiente curso, etc."),
]

GUIA_LLENADO = {
    "objetivo_general": (
        "Escribe en uno o dos enunciados qué será capaz de hacer el alumno al terminar el curso. "
        "Empieza con un verbo observable (analizar, diseñar, resolver, implementar) y evita verbos "
        "vagos como «conocer» o «entender». Debe ser coherente con el programa oficial de la materia.",
        "Al finalizar el curso, el alumno diseñará e implementará circuitos digitales combinacionales y "
        "secuenciales para resolver problemas de control sencillos."),
    "competencias": (
        "Agrega una competencia por renglón: lo que el alumno sabrá hacer, no los temas. "
        "Entre 3 y 6 suele ser suficiente. Usa el botón «Agregar competencia» para cada una.",
        "Analiza circuitos en corriente directa aplicando las leyes de Kirchhoff.\n"
        "Trabaja en equipo para diseñar y documentar un prototipo."),
    "unidades": (
        "Una tarjeta por unidad del programa, en el orden en que la impartirás. Indica las horas "
        "aproximadas y los temas principales (puedes separarlos por comas o en renglones). "
        "La suma de horas debería acercarse a las horas totales de la materia.",
        "Unidad: Leyes de Kirchhoff · Horas: 12 · Temas: ley de corrientes, ley de voltajes, "
        "análisis de mallas y nodos."),
    "actividades": (
        "Prácticas, tareas, exposiciones, visitas o laboratorios que tienes planeados, con la fecha "
        "aproximada y la unidad a la que pertenecen. La fecha debe estar dentro del periodo escolar; "
        "si no la sabes exacta, pon la semana en que esperas hacerla.",
        "Práctica 3: medición de voltajes en un divisor resistivo · 10/09/2027 · Unidad 2"),
    "examenes": (
        "Registra cada examen parcial y el final con su fecha y los temas que evalúa. "
        "Estas fechas alimentan las estadísticas de la coordinación para detectar días en los que "
        "los alumnos tienen demasiados exámenes, así que captúralas aunque sean tentativas.",
        "Primer parcial · 24/09/2027 · Unidades 1 y 2"),
    "proyectos": (
        "Proyectos de mediano o largo plazo: nombre, fecha de entrega y una descripción breve de "
        "qué deben entregar los alumnos. Si no hay proyecto en tu materia, deja la sección vacía.",
        "Fuente de voltaje regulada · Entrega: 26/11/2027 · Diseño, simulación, armado y reporte técnico."),
    "evaluacion": (
        "Cada criterio con su porcentaje. Los porcentajes deben sumar exactamente 100 %: el formulario "
        "te muestra la suma mientras capturas y no deja guardar si pasa de 100 %. Usa nombres claros "
        "(Exámenes parciales, Prácticas, Proyecto final, Participación) para que las estadísticas los agrupen.",
        "Exámenes parciales 40 % · Prácticas 30 % · Proyecto final 30 %"),
    "bibliografia": (
        "Una referencia por renglón: autor, título, edición, editorial y año. Primero la bibliografía "
        "básica y después la complementaria o los recursos en línea.",
        "Boylestad, R. Introducción al análisis de circuitos, 13a ed., Pearson, 2017."),
    "observaciones": (
        "Información útil para coordinación y para los maestros de las materias seriadas: el perfil "
        "con el que esperas recibir a los alumnos, lo que necesitan reforzar y lo que deben dominar al "
        "salir de tu materia.",
        "Los alumnos llegan con poca práctica en álgebra de números complejos; se dedican dos sesiones "
        "de repaso. Al salir deben manejar el multímetro y el osciloscopio con soltura."),
}
for _s in ESQUEMA:
    _s.instrucciones, _s.ejemplo = GUIA_LLENADO.get(_s.clave, ("", ""))

POR_CLAVE = {s.clave: s for s in ESQUEMA}


def contenido_vacio():
    return {s.clave: ("" if s.tipo == "texto" else []) for s in ESQUEMA}


def completar(contenido):
    """Devuelve el contenido con todas las secciones (las faltantes vacías)."""
    base = contenido_vacio()
    if isinstance(contenido, dict):
        for s in ESQUEMA:
            valor = contenido.get(s.clave)
            if s.tipo == "texto" and isinstance(valor, str):
                base[s.clave] = valor
            elif s.tipo != "texto" and isinstance(valor, list):
                base[s.clave] = valor
    return base


def _texto(valor, maximo=MAX_TEXTO):
    return "" if valor is None else str(valor).strip()[:maximo]


def normalizar(datos, periodo=None):
    """Valida y limpia el contenido. Devuelve (contenido, errores, avisos)."""
    if not isinstance(datos, dict):
        return None, ["El contenido debe ser un objeto JSON."], []
    errores, avisos = [], []
    limpio = {}
    for s in ESQUEMA:
        crudo = datos.get(s.clave)
        if s.tipo == "texto":
            limpio[s.clave] = _texto(crudo)
            if s.requerido and not limpio[s.clave]:
                errores.append(f"«{s.titulo}» es obligatorio.")
            continue
        if crudo is None:
            crudo = []
        if not isinstance(crudo, list):
            errores.append(f"«{s.titulo}» debe ser una lista.")
            limpio[s.clave] = []
            continue
        if s.tipo == "lista":
            limpio[s.clave] = [_texto(v, 1000) for v in crudo if _texto(v)][:MAX_RENGLONES]
            continue
        renglones = []
        for i, r in enumerate(crudo[:MAX_RENGLONES], start=1):
            if not isinstance(r, dict):
                errores.append(f"{s.titulo}: el renglón {i} no es válido.")
                continue
            if not any(_texto(r.get(c.nombre)) for c in s.campos):
                continue  # renglón vacío
            fila = {}
            for c in s.campos:
                valor = _texto(r.get(c.nombre), MAX_TEXTO if c.tipo == "texto_largo" else 300)
                if c.requerido and not valor:
                    errores.append(f"{s.titulo}: falta «{c.etiqueta}» en el renglón {i}.")
                if c.tipo in ("entero", "porcentaje"):
                    if valor == "":
                        valor = None
                    elif not valor.isdigit():
                        errores.append(f"{s.titulo}: «{c.etiqueta}» del renglón {i} debe ser un número entero.")
                        valor = None
                    else:
                        valor = int(valor)
                        tope = 100 if c.tipo == "porcentaje" else 1000
                        if valor > tope:
                            errores.append(f"{s.titulo}: «{c.etiqueta}» del renglón {i} no puede pasar de {tope}.")
                elif c.tipo == "fecha":
                    if valor == "":
                        valor = None
                    else:
                        try:
                            f = date.fromisoformat(valor)
                            if periodo and not (periodo["fecha_inicio"] <= f <= periodo["fecha_fin"]):
                                avisos.append(f"{s.titulo}: la fecha {f.strftime('%d/%m/%Y')} (renglón {i}) "
                                              f"está fuera del periodo {periodo['nombre']}.")
                        except ValueError:
                            errores.append(f"{s.titulo}: la fecha del renglón {i} no es válida.")
                            valor = None
                fila[c.nombre] = valor
            renglones.append(fila)
        limpio[s.clave] = renglones

    suma = sum(r.get("porcentaje") or 0 for r in limpio.get("evaluacion", []))
    if suma > 100:
        errores.append(f"Los criterios de evaluación suman {suma} %; no pueden pasar de 100 %.")
    elif limpio.get("evaluacion") and suma != 100:
        avisos.append(f"Los criterios de evaluación suman {suma} %; lo ideal es 100 %.")
    return limpio, errores, avisos


def desde_formulario(form):
    """Arma el diccionario de contenido a partir de los campos del formulario HTML.

    Los campos de tabla llegan como listas paralelas: <seccion>__<campo>.
    """
    datos = {}
    for s in ESQUEMA:
        if s.tipo == "texto":
            datos[s.clave] = form.get(s.clave, "")
        elif s.tipo == "lista":
            datos[s.clave] = form.getlist(s.clave)
        else:
            columnas = [form.getlist(f"{s.clave}__{c.nombre}") for c in s.campos]
            datos[s.clave] = [dict(zip([c.nombre for c in s.campos], fila)) for fila in zip(*columnas)]
    return datos


def seccion_llena(seccion, valor):
    return bool(valor.strip()) if seccion.tipo == "texto" else bool(valor)


def completitud(contenido):
    """Porcentaje (0-100) de secciones con información."""
    c = completar(contenido)
    llenas = sum(1 for s in ESQUEMA if seccion_llena(s, c[s.clave]))
    return round(100 * llenas / len(ESQUEMA))
