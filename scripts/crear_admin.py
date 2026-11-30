"""Crea el primer usuario superadministrador en una base nueva (servidor real).

Uso:
  python scripts/crear_admin.py
Pide nombre, correo y contraseña en la terminal (la contraseña no se muestra).
"""
import getpass
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt  # noqa: E402
import pymysql  # noqa: E402

from app.auth import validar_password_nueva  # noqa: E402
from app.config import Config  # noqa: E402


def preguntar(texto, obligatorio=True):
    while True:
        valor = input(texto).strip()
        if valor or not obligatorio:
            return valor
        print("  Este dato es obligatorio.")


def main():
    print("Crear usuario superadministrador\n")
    nombre = preguntar("Nombre(s): ")
    paterno = preguntar("Apellido paterno: ")
    materno = preguntar("Apellido materno (opcional): ", obligatorio=False) or None
    email = preguntar("Correo: ").lower()
    while True:
        password = getpass.getpass("Contraseña: ")
        error = validar_password_nueva(password, getpass.getpass("Confirmar contraseña: "), email)
        if not error:
            break
        print("  " + error)

    con = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                          password=Config.DB_PASSWORD, database=Config.DB_NAME, charset="utf8mb4", autocommit=True)
    with con.cursor() as cur:
        cur.execute("SELECT id FROM roles WHERE nombre = 'superadmin'")
        rol = cur.fetchone()
        if not rol:
            sys.exit("No existe el rol 'superadmin'. ¿Ya ejecutaste sql/01_esquema.sql?")
        cur.execute("SELECT id FROM usuarios WHERE email = %s", (email,))
        if cur.fetchone():
            sys.exit("Ya existe un usuario con ese correo.")
        hash_ = bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()
        cur.execute("""INSERT INTO usuarios (nombre, apellido_paterno, apellido_materno, email, password_hash, rol_id)
                       VALUES (%s, %s, %s, %s, %s, %s)""", (nombre, paterno, materno, email, hash_, rol[0]))
    con.close()
    print(f"\nListo. Ya puedes entrar con {email}.")


if __name__ == "__main__":
    main()
