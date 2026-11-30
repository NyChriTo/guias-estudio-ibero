"""Asigna contraseñas (hash bcrypt) a usuarios desde la terminal.

Los usuarios de prueba del script SQL traen 'REEMPLAZAR_CON_HASH_BCRYPT'
y no pueden iniciar sesión hasta que se les asigne una contraseña.

Uso:
  python scripts/asignar_password.py correo@universidad.edu  NuevaContraseña
  python scripts/asignar_password.py --pendientes  ContraseñaDePrueba
      (asigna la misma contraseña a todos los usuarios que aún no tienen hash)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt  # noqa: E402
import pymysql  # noqa: E402

from app.config import Config  # noqa: E402


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    objetivo, password = sys.argv[1], sys.argv[2]
    if len(password) < 8:
        sys.exit("La contraseña debe tener al menos 8 caracteres.")
    hash_ = bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()
    con = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                          password=Config.DB_PASSWORD, database=Config.DB_NAME,
                          charset="utf8mb4", autocommit=True)
    with con.cursor() as cur:
        if objetivo == "--pendientes":
            n = cur.execute("UPDATE usuarios SET password_hash = %s WHERE password_hash NOT LIKE '$2%%'",
                            (hash_,))
        else:
            n = cur.execute("UPDATE usuarios SET password_hash = %s WHERE email = %s", (hash_, objetivo.lower()))
    con.close()
    print(f"Contraseña asignada a {n} usuario(s).")


if __name__ == "__main__":
    main()
