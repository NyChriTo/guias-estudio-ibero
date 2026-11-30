"""Llena la base recién creada con datos de demostración.

  * Asigna la misma contraseña a todos los usuarios de prueba.
  * Captura varias guías (usando sp_guardar_plan, igual que la app).
  * Cierra una guía, agrega retroalimentación, mensajes y temas del foro.

Uso (después de cargar sql/01_esquema.sql y sql/02_datos_prueba.sql):
  python scripts/cargar_demo.py              # contraseña: Prueba123
  python scripts/cargar_demo.py OtraClave1
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt  # noqa: E402
import pymysql  # noqa: E402
import pymysql.cursors  # noqa: E402

from app.config import Config  # noqa: E402
from app.esquema import completar  # noqa: E402

GUIAS = {
    ("laura@universidad.edu", "FP101", "Primavera 2026"): {
        "objetivo_general": "Que el alumno resuelva problemas sencillos diseñando algoritmos y programándolos en Python.",
        "competencias": ["Analiza un problema y lo descompone en pasos", "Escribe programas con condicionales y ciclos",
                         "Usa funciones y listas para organizar su código"],
        "unidades": [{"nombre": "Algoritmos y diagramas", "horas": 12, "temas": "Pseudocódigo, diagramas de flujo"},
                     {"nombre": "Python básico", "horas": 20, "temas": "Variables, tipos, entrada/salida, condicionales"},
                     {"nombre": "Ciclos y funciones", "horas": 24, "temas": "while, for, funciones, listas"}],
        "actividades": [{"descripcion": "Práctica: calculadora de IMC", "fecha": "2026-02-10", "unidad": "Unidad 2"},
                        {"descripcion": "Retos de ciclos en parejas", "fecha": "2026-03-17", "unidad": "Unidad 3"}],
        "examenes": [{"nombre": "Primer parcial", "fecha": "2026-02-26", "temas": "Algoritmos y Python básico"},
                     {"nombre": "Segundo parcial", "fecha": "2026-04-23", "temas": "Ciclos y funciones"},
                     {"nombre": "Final", "fecha": "2026-06-04", "temas": "Todo el curso"}],
        "proyectos": [{"nombre": "Juego de adivinanzas", "fecha_entrega": "2026-05-28", "descripcion": "Programa de consola con funciones y listas"}],
        "evaluacion": [{"criterio": "Exámenes parciales", "porcentaje": 40}, {"criterio": "Prácticas", "porcentaje": 30},
                       {"criterio": "Proyecto final", "porcentaje": 30}],
        "bibliografia": ["Downey, A. Think Python, 2a ed., O'Reilly, 2015"],
        "observaciones": "Los alumnos salen dominando ciclos y funciones; las listas quedan en nivel básico.",
    },
    ("laura@universidad.edu", "FP101", "Otoño 2026"): {
        "objetivo_general": "Que el alumno resuelva problemas sencillos diseñando algoritmos y programándolos en Python.",
        "competencias": ["Analiza un problema y lo descompone en pasos", "Escribe programas con condicionales y ciclos",
                         "Usa funciones, listas y diccionarios"],
        "unidades": [{"nombre": "Algoritmos y diagramas", "horas": 10, "temas": "Pseudocódigo, diagramas de flujo"},
                     {"nombre": "Python básico", "horas": 20, "temas": "Variables, tipos, condicionales"},
                     {"nombre": "Ciclos, funciones y colecciones", "horas": 26, "temas": "for, while, funciones, listas, diccionarios"}],
        "actividades": [{"descripcion": "Práctica: conversor de unidades", "fecha": "2026-09-01", "unidad": "Unidad 2"},
                        {"descripcion": "Kata de ciclos en parejas", "fecha": "2026-10-06", "unidad": "Unidad 3"},
                        {"descripcion": "Exposición de algoritmos por equipos", "fecha": "2026-08-25", "unidad": "Unidad 1"}],
        "examenes": [{"nombre": "Primer parcial", "fecha": "2026-09-17", "temas": "Unidades 1 y 2"},
                     {"nombre": "Segundo parcial", "fecha": "2026-10-22", "temas": "Unidad 3"},
                     {"nombre": "Final", "fecha": "2026-12-03", "temas": "Todo el curso"}],
        "proyectos": [{"nombre": "Agenda de contactos", "fecha_entrega": "2026-11-26", "descripcion": "Programa con menú, funciones y diccionarios"}],
        "evaluacion": [{"criterio": "Exámenes parciales", "porcentaje": 40}, {"criterio": "Prácticas", "porcentaje": 30},
                       {"criterio": "Proyecto final", "porcentaje": 30}],
        "bibliografia": ["Downey, A. Think Python, 2a ed., O'Reilly, 2015", "Documentación oficial de Python 3"],
        "observaciones": "Este semestre se agregan diccionarios para que lleguen mejor preparados a Programación Aplicada.",
    },
    ("juan@universidad.edu", "PA201", "Otoño 2026"): {
        "objetivo_general": "Aplicar estructuras de datos y técnicas de programación para resolver problemas de ingeniería.",
        "competencias": ["Selecciona la estructura de datos adecuada", "Implementa búsqueda y ordenamiento",
                         "Lee y escribe archivos"],
        "unidades": [{"nombre": "Repaso y colecciones", "horas": 10, "temas": "Listas, tuplas, diccionarios, conjuntos"},
                     {"nombre": "Búsqueda y ordenamiento", "horas": 18, "temas": "Búsqueda binaria, burbuja, merge sort"},
                     {"nombre": "Archivos y excepciones", "horas": 14, "temas": "CSV, JSON, try/except"}],
        "actividades": [{"descripcion": "Práctica: ordenamiento de calificaciones", "fecha": "2026-09-24", "unidad": "Unidad 2"},
                        {"descripcion": "Lectura de CSV de sensores", "fecha": "2026-11-05", "unidad": "Unidad 3"}],
        "examenes": [{"nombre": "Primer parcial", "fecha": "2026-09-17", "temas": "Colecciones"},
                     {"nombre": "Segundo parcial", "fecha": "2026-10-29", "temas": "Búsqueda y ordenamiento"}],
        "proyectos": [{"nombre": "Analizador de datos de sensores", "fecha_entrega": "2026-12-01", "descripcion": "Lee CSV, ordena y genera reporte"}],
        "evaluacion": [{"criterio": "Exámenes parciales", "porcentaje": 40}, {"criterio": "Prácticas", "porcentaje": 25},
                       {"criterio": "Proyecto final", "porcentaje": 25}],
        "bibliografia": ["Cormen et al. Introduction to Algorithms, 3a ed."],
        "observaciones": "Se espera que el alumno llegue a POO manejando archivos y diccionarios con soltura.",
    },
    ("carlos@universidad.edu", "POO301", "Otoño 2026"): {
        "objetivo_general": "Diseñar programas orientados a objetos aplicando encapsulamiento, herencia y polimorfismo.",
        "competencias": ["Modela problemas con clases", "Aplica herencia y polimorfismo"],
        "unidades": [{"nombre": "Clases y objetos", "horas": 14, "temas": "Atributos, métodos, constructores"},
                     {"nombre": "Herencia y polimorfismo", "horas": 16, "temas": "Herencia simple, clases abstractas"}],
        "actividades": [{"descripcion": "Modelado UML de una biblioteca", "fecha": "2026-09-08", "unidad": "Unidad 1"}],
        "examenes": [{"nombre": "Primer parcial", "fecha": "2026-09-17", "temas": "Clases y objetos"}],
        "proyectos": [],
        "evaluacion": [{"criterio": "Exámenes parciales", "porcentaje": 50}, {"criterio": "Proyecto final", "porcentaje": 50}],
        "bibliografia": [],
        "observaciones": "",
    },
    ("maria@universidad.edu", "CAL101", "Otoño 2026"): {
        "objetivo_general": "Comprender y aplicar el concepto de derivada en problemas de razón de cambio y optimización.",
        "competencias": ["Calcula límites", "Deriva funciones algebraicas y trascendentes", "Resuelve problemas de optimización"],
        "unidades": [{"nombre": "Límites", "horas": 16, "temas": "Límites laterales, continuidad"},
                     {"nombre": "Derivadas", "horas": 24, "temas": "Reglas de derivación, regla de la cadena"},
                     {"nombre": "Aplicaciones", "horas": 20, "temas": "Máximos y mínimos, razón de cambio"}],
        "actividades": [{"descripcion": "Taller de ejercicios de límites", "fecha": "2026-08-27", "unidad": "Unidad 1"},
                        {"descripcion": "Problemas de optimización en equipos", "fecha": "2026-11-12", "unidad": "Unidad 3"}],
        "examenes": [{"nombre": "Primer parcial", "fecha": "2026-09-17", "temas": "Límites"},
                     {"nombre": "Segundo parcial", "fecha": "2026-10-22", "temas": "Derivadas"},
                     {"nombre": "Tercer parcial", "fecha": "2026-11-26", "temas": "Aplicaciones"}],
        "proyectos": [],
        "evaluacion": [{"criterio": "Exámenes parciales", "porcentaje": 70}, {"criterio": "Tareas", "porcentaje": 30}],
        "bibliografia": ["Stewart, J. Cálculo de una variable, 8a ed."],
        "observaciones": "",
    },
    ("maria@universidad.edu", "FIS101", "Otoño 2026"): {
        "objetivo_general": "Analizar el movimiento de partículas aplicando las leyes de Newton.",
        "competencias": ["Aplica cinemática en una dimensión", "Resuelve problemas con leyes de Newton"],
        "unidades": [{"nombre": "Cinemática", "horas": 18, "temas": "MRU, MRUA, caída libre"}],
        "actividades": [{"descripcion": "Laboratorio: caída libre", "fecha": "2026-09-10", "unidad": "Unidad 1"}],
        "examenes": [{"nombre": "Primer parcial", "fecha": "2026-09-24", "temas": "Cinemática"}],
        "proyectos": [], "evaluacion": [], "bibliografia": [], "observaciones": "",
    },
    ("pedro@universidad.edu", "CIR201", "Otoño 2026"): {
        "objetivo_general": "Analizar circuitos eléctricos en corriente directa usando leyes de Kirchhoff.",
        "competencias": [], "unidades": [], "actividades": [],
        "examenes": [{"nombre": "Primer parcial", "fecha": "2026-09-17", "temas": "Ley de Ohm y Kirchhoff"}],
        "proyectos": [], "evaluacion": [], "bibliografia": [], "observaciones": "",
    },
}

MENSAJES = [
    ("coordinador@universidad.edu", "juan@universidad.edu", "Hola Juan, ¿cómo vas con la guía de Programación Aplicada? Me falta ver tus fechas de examen del tercer parcial."),
    ("juan@universidad.edu", "coordinador@universidad.edu", "Hola Ana, ya casi. Esta semana subo el tercer parcial y la bibliografía complementaria."),
    ("coordinador@universidad.edu", "juan@universidad.edu", "Perfecto, gracias. Revisa también que la evaluación sume 100 %."),
    ("jefe.cb@universidad.edu", "maria@universidad.edu", "María, en Física I faltan los criterios de evaluación. ¿Los puedes agregar antes del viernes?"),
]

FORO = [
    ("laura@universidad.edu", "tips", "Katas de programación en parejas: me funcionaron muy bien",
     "Este semestre probé hacer katas de 20 minutos en parejas al inicio de clase. La participación subió muchísimo y los alumnos llegan mejor al parcial. ¿Alguien más lo ha intentado?",
     [("juan@universidad.edu", "¡Sí! En Aplicada lo hago con problemas de ordenamiento. Recomiendo rotar las parejas cada semana."),
      ("carlos@universidad.edu", "Lo voy a probar en POO con ejercicios de modelado. Gracias por compartir.")]),
    ("maria@universidad.edu", "inquietudes", "Choque de parciales el 17 de septiembre",
     "Varios alumnos de IMT me comentan que tienen 4 parciales el mismo día (17/09). ¿Podemos coordinarnos entre academias para escalonar las fechas?",
     [("coordinador.mec@universidad.edu", "Buen punto, María. Lo revisamos en la próxima reunión de coordinación.")]),
    ("sofia@universidad.edu", "ideas", "Banco compartido de rúbricas",
     "Propongo crear una carpeta común con rúbricas de proyectos y exposiciones para que todos podamos reutilizarlas.", []),
]


def main():
    password = sys.argv[1] if len(sys.argv) > 1 else "Prueba123"
    con = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                          password=Config.DB_PASSWORD, database=Config.DB_NAME, charset="utf8mb4",
                          cursorclass=pymysql.cursors.DictCursor, autocommit=True)
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) AS n FROM versiones")
    if cur.fetchone()["n"]:
        sys.exit("La base ya tiene guías capturadas; recárgala (sql/00, 01 y 02) antes de usar este script.")

    hash_ = bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()
    cur.execute("UPDATE usuarios SET password_hash = %s WHERE password_hash NOT LIKE '$2%%'", (hash_,))
    print(f"Contraseña '{password}' asignada a {cur.rowcount} usuario(s).")

    def uid(email):
        cur.execute("SELECT id FROM usuarios WHERE email = %s", (email,))
        return cur.fetchone()["id"]

    for (email, materia, periodo), contenido in GUIAS.items():
        cur.execute("""SELECT d.plan_id, d.periodo_id FROM v_planes_detalle d
                        WHERE d.maestro_email = %s AND d.materia_clave = %s AND d.periodo = %s""",
                    (email, materia, periodo))
        plan = cur.fetchone()
        cur.callproc("sp_guardar_plan", (plan["plan_id"], uid(email), plan["periodo_id"],
                                         json.dumps(completar(contenido), ensure_ascii=False), "Captura inicial", 0))
    print(f"{len(GUIAS)} guías capturadas.")

    cur.execute("""SELECT plan_id FROM v_planes_detalle
                    WHERE maestro_email = 'laura@universidad.edu' AND periodo = 'Primavera 2026'""")
    cur.callproc("sp_cerrar_plan", (cur.fetchone()["plan_id"], uid("coordinador@universidad.edu"), "Semestre concluido"))

    cur.execute("SELECT plan_id FROM v_planes_detalle WHERE maestro_email = 'juan@universidad.edu'")
    plan_juan = cur.fetchone()["plan_id"]
    cur.execute("""INSERT INTO retroalimentaciones_plan (plan_trabajo_id, version_id, autor_usuario_id, comentario)
                   SELECT %s, MAX(id), %s, %s FROM versiones WHERE plan_trabajo_id = %s""",
                (plan_juan, uid("coordinador@universidad.edu"),
                 "La evaluación suma 90 %. Falta asignar el 10 % restante (¿participación?).", plan_juan))

    for de, para, texto in MENSAJES:
        cur.execute("INSERT INTO mensajes_directos (remitente_id, destinatario_id, texto) VALUES (%s, %s, %s)",
                    (uid(de), uid(para), texto))
    cur.execute("""UPDATE mensajes_directos SET leido_en = NOW()
                    WHERE destinatario_id = %s""", (uid("coordinador@universidad.edu"),))

    for autor, cat, titulo, cuerpo, respuestas in FORO:
        cur.execute("INSERT INTO foro_temas (autor_usuario_id, categoria, titulo, cuerpo) VALUES (%s, %s, %s, %s)",
                    (uid(autor), cat, titulo, cuerpo))
        tema_id = cur.lastrowid
        for r_autor, r_cuerpo in respuestas:
            cur.execute("INSERT INTO foro_respuestas (tema_id, autor_usuario_id, cuerpo) VALUES (%s, %s, %s)",
                        (tema_id, uid(r_autor), r_cuerpo))
            cur.execute("INSERT INTO foro_votos (respuesta_id, usuario_id) VALUES (%s, %s)",
                        (cur.lastrowid, uid(autor)))
    cur.execute("UPDATE foro_temas SET fijado = TRUE WHERE titulo LIKE 'Choque de parciales%%'")
    print("Retroalimentación, mensajes y foro de ejemplo creados.")
    con.close()


if __name__ == "__main__":
    main()
