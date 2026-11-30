# Instalación en servidor

Esta guía sirve para publicar **Guías de Estudio** en un servidor de la universidad. Está pensada para entregarse al área de Sistemas: cada paso se puede seguir tal cual.

> Para desarrollo en una computadora personal, basta con el [README](../README.md).

## 1. Qué se necesita

| Recurso | Recomendado |
|---|---|
| Servidor | Linux Ubuntu Server 22.04/24.04 (2 vCPU, 2 GB RAM, 20 GB de disco alcanzan para cientos de usuarios) |
| Base de datos | MySQL 8.0.16 o superior (puede estar en el mismo servidor) |
| Python | 3.10 o superior |
| Dominio | Por ejemplo `guias.ibero.mx`, apuntando a la IP del servidor |
| Certificado HTTPS | El institucional o uno gratuito de Let's Encrypt (certbot) |
| Correo saliente (SMTP) | Una cuenta institucional para enviar los enlaces de recuperación de contraseña (por ejemplo `no-responder@…`) |

También se puede instalar en Windows Server: se explica al final (sección 10).

## 2. Preparar el servidor (Ubuntu)

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip mysql-server nginx git
sudo adduser --system --group --home /opt/guias-estudio guias
```

## 3. Base de datos

```bash
sudo mysql_secure_installation          # si MySQL es nuevo

# Crear la estructura (NO borra nada; incluye roles y permisos)
sudo mysql < sql/01_esquema.sql

# Usuario de la aplicación con permisos mínimos
sudo mysql -e "CREATE USER 'planes_app'@'localhost' IDENTIFIED BY 'CONTRASEÑA-LARGA-Y-SEGURA';
  GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON planes_trabajo_db.* TO 'planes_app'@'localhost';"
```

> ⚠️ En el servidor real **no** se ejecutan `sql/00_reiniciar_desarrollo.sql` (borra la base) ni `sql/02_datos_prueba.sql` (datos de ejemplo).

## 4. Código de la aplicación

```bash
sudo -u guias git clone https://github.com/<organizacion>/guias-estudio-ibero.git /opt/guias-estudio
cd /opt/guias-estudio
sudo -u guias python3 -m venv .venv
sudo -u guias .venv/bin/pip install -r requirements-servidor.txt
```

Si el repositorio es privado, se clona con una *deploy key* o un token de solo lectura.

## 5. Configuración (`.env`)

```bash
sudo -u guias cp .env.example .env
sudo -u guias nano .env
sudo chmod 600 .env
```

Valores que **sí o sí** hay que cambiar:

| Variable | Valor |
|---|---|
| `SECRET_KEY` | Resultado de `python3 -c "import secrets; print(secrets.token_hex(32))"` |
| `DB_PASSWORD` | La contraseña del usuario `planes_app` |
| `URL_BASE` | `https://guias.ibero.mx` (el dominio real, sin `/` al final) |
| `COOKIE_SEGURA` | `1` |
| `DETRAS_DE_PROXY` | `1` (porque nginx atiende primero) |
| `FLASK_DEBUG` | `0` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USUARIO`, `SMTP_PASSWORD`, `SMTP_REMITENTE`, `SMTP_TLS` | Datos del correo institucional. Para Office 365 suelen ser `smtp.office365.com`, `587` y `SMTP_TLS=1`. Para Gmail/Google Workspace, `smtp.gmail.com`, `587` y una contraseña de aplicación. |

> Si `SMTP_HOST` se deja vacío, el sistema funciona, pero **no** envía los correos de recuperación: los escribe en el registro del servidor.

## 6. Primer administrador

```bash
cd /opt/guias-estudio
sudo -u guias .venv/bin/python scripts/crear_admin.py
```

El script pide nombre, correo y contraseña. Con esa cuenta se entra al sitio y, en **Administración**, se dan de alta los catálogos en este orden:

1. Periodos
2. Academias y coordinaciones
3. Carreras
4. Materias (con su academia y su coordinación a cargo)
5. Plan de estudios (materias por carrera) y seriación
6. Usuarios (maestros, coordinadores, jefes de academia)
7. Coordinadores por coordinación y jefes de academia
8. Grupos y asignaciones docentes (cada asignación crea la guía del maestro)

Los usuarios nuevos pueden fijar su propia contraseña con «¿Olvidaste tu contraseña?». También el superadministrador puede enviarles el enlace desde la ficha de cada usuario.

## 7. Servicio de la aplicación (gunicorn + systemd)

```bash
sudo cp deploy/guias-estudio.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now guias-estudio
sudo systemctl status guias-estudio        # debe decir "active (running)"
curl http://127.0.0.1:8000/api/salud        # {"ok":true}
```

Los registros se consultan con `sudo journalctl -u guias-estudio -f`.

## 8. nginx y HTTPS

```bash
sudo cp deploy/nginx-guias-estudio.conf /etc/nginx/sites-available/guias-estudio
sudo nano /etc/nginx/sites-available/guias-estudio   # cambiar dominio y rutas del certificado
sudo ln -s /etc/nginx/sites-available/guias-estudio /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Para un certificado gratuito (si no se usa el institucional):

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d guias.ibero.mx
```

## 9. Respaldos

```bash
sudo mkdir -p /var/backups/guias-estudio
sudo crontab -e
# agregar:
15 2 * * * /opt/guias-estudio/deploy/respaldo.sh >> /var/log/guias-respaldo.log 2>&1
```

El script guarda un respaldo comprimido diario y conserva 30 días. **Conviene copiar los respaldos fuera del servidor** (por ejemplo, a un almacenamiento institucional).

Para restaurar un respaldo:

```bash
gunzip < /var/backups/guias-estudio/planes_trabajo_db_AAAAMMDD_HHMM.sql.gz | sudo mysql planes_trabajo_db
```

## 10. Windows Server (alternativa)

1. Instalar Python 3.10+ y MySQL 8 (MySQL Installer).
2. Hacer los pasos 3 a 6 en PowerShell. Se usa `.venv\Scripts\pip install -r requirements-servidor.txt`, que instala **waitress** en lugar de gunicorn.
3. Arrancar con `.venv\Scripts\waitress-serve --listen=127.0.0.1:8000 wsgi:app`. Para dejarlo como servicio de Windows se puede usar NSSM.
4. Publicar con IIS como proxy inverso (módulos *URL Rewrite* y *ARR*) hacia `http://127.0.0.1:8000`, con el certificado HTTPS en IIS, y `DETRAS_DE_PROXY=1`.
5. Programar el respaldo con el Programador de tareas, usando `mysqldump --single-transaction --routines --triggers planes_trabajo_db`.

## 11. Actualizar a una versión nueva

```bash
cd /opt/guias-estudio
sudo deploy/respaldo.sh                       # respaldo antes de actualizar
sudo -u guias git pull
sudo -u guias .venv/bin/pip install -r requirements-servidor.txt
# si la versión trae cambios de base de datos, vendrán en sql/ con instrucciones
sudo systemctl restart guias-estudio
```

## 12. Lista de verificación final

- [ ] `https://dominio` abre el inicio de sesión institucional con candado (HTTPS).
- [ ] `http://dominio` redirige a `https://`.
- [ ] Se puede entrar con el superadministrador.
- [ ] «¿Olvidaste tu contraseña?» envía el correo y el enlace funciona.
- [ ] `.env` tiene permisos `600` y **no** está en el repositorio.
- [ ] El respaldo diario aparece en `/var/backups/guias-estudio`.
- [ ] No se cargaron `00_reiniciar_desarrollo.sql` ni `02_datos_prueba.sql`.
- [ ] El puerto 3306 (MySQL) **no** está abierto a internet.
