"""Conexión a MySQL y funciones de ayuda para SELECT / INSERT / UPDATE / DELETE."""
import json

import pymysql
import pymysql.cursors
from flask import current_app, g, request

# Códigos de error de MySQL que traducimos a mensajes amigables
ERR_SIGNAL = 1644          # SIGNAL SQLSTATE '45000' de los procedimientos/triggers
ERR_DUPLICADO = 1062       # UNIQUE repetido
ERR_FK_PADRE = (1451, 1217)  # no se puede borrar: tiene registros que dependen de él
ERR_FK_HIJO = 1452         # el registro referenciado no existe
ERR_CHECK = 3819           # falla un CHECK


def get_db():
    if "db" not in g:
        cfg = current_app.config
        g.db = pymysql.connect(
            host=cfg["DB_HOST"],
            port=cfg["DB_PORT"],
            user=cfg["DB_USER"],
            password=cfg["DB_PASSWORD"],
            database=cfg["DB_NAME"],
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
        )
    return g.db


def cerrar_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def consultar(sql, params=()):
    """SELECT que devuelve una lista de diccionarios."""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def uno(sql, params=()):
    """SELECT que devuelve un solo diccionario (o None)."""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def ejecutar(sql, params=()):
    """INSERT / UPDATE / DELETE. Devuelve (lastrowid, filas_afectadas)."""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.lastrowid, cur.rowcount


class transaccion:
    """Uso: `with transaccion() as cur:` -> COMMIT al salir o ROLLBACK si hay error."""

    def __enter__(self):
        self.db = get_db()
        self.db.begin()
        self.cur = self.db.cursor()
        return self.cur

    def __exit__(self, tipo, _valor, _tb):
        self.cur.close()
        if tipo is None:
            self.db.commit()
        else:
            self.db.rollback()
        return False


def mensaje_error(exc):
    """Convierte un error de MySQL en un texto entendible para el usuario."""
    codigo = exc.args[0] if exc.args else None
    texto = exc.args[1] if len(exc.args) > 1 else str(exc)
    if codigo == ERR_SIGNAL:
        return texto  # mensajes escritos en los procedimientos almacenados
    if codigo == ERR_DUPLICADO:
        return "Ya existe un registro con ese valor (clave, nombre o correo repetido)."
    if codigo in ERR_FK_PADRE:
        return ("No se puede borrar porque hay otros registros que dependen de este. "
                "Puedes desactivarlo en lugar de borrarlo.")
    if codigo == ERR_FK_HIJO:
        return "Uno de los registros seleccionados no existe."
    if codigo == ERR_CHECK:
        return "Algún valor no cumple las reglas de la base de datos (fechas, créditos o semestre)."
    current_app.logger.exception("Error de base de datos no controlado")
    return "Ocurrió un error en la base de datos."


def auditar(accion, entidad, entidad_id=None, descripcion=None, metadata=None, usuario_id="actual"):
    """Inserta un renglón en auditoria_eventos."""
    if usuario_id == "actual":
        usuario = g.get("usuario")
        usuario_id = usuario["id"] if usuario else None
    ejecutar(
        """INSERT INTO auditoria_eventos
               (usuario_id, accion, entidad, entidad_id, descripcion, ip_origen, user_agent, metadata)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (
            usuario_id, accion, entidad, entidad_id, descripcion,
            request.remote_addr, request.headers.get("User-Agent"),
            json.dumps(metadata, ensure_ascii=False, default=str) if metadata is not None else None,
        ),
    )
