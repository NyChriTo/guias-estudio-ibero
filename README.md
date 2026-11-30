# Guías de Estudio: planes de trabajo docentes

Aplicación web para la **Universidad Iberoamericana Ciudad de México, Coordinación de Electrónica** (Python 3.10+, Flask y MySQL 8) donde:

- Los maestros capturan su guía de estudio del semestre.
- Coordinadores, jefes de academia y administradores dan seguimiento a las guías y envían mensajes directos a los maestros.
- Todos participan en un foro docente.
- El administrador consulta estadísticas y exporta toda la información.

## Roles

El rol se determina automáticamente al iniciar sesión, según `usuarios.rol_id`.

| Rol | Guías que **ve** | Guías que **edita** | Además |
|---|---|---|---|
| **Maestro** | Las suyas, más las de **toda la cadena de seriación** de sus materias: todas las anteriores y todas las posteriores (solo lectura) | Solo las suyas, mientras no estén cerradas | Mensajes con sus supervisores, foro |
| **Coordinador** | Las de todas las materias de las carreras de su coordinación, sin importar la academia | Ninguna ajena | Mensajes a esos maestros, retroalimentación, cerrar/reabrir guías de las materias a cargo de su coordinación |
| **Jefe de academia** | Las de las materias de su academia (por ejemplo, Ciencias Básicas: cálculo, física…) | Ninguna ajena | Mensajes a esos maestros, retroalimentación |
| **Administrador** | Todas | Ninguna | **Estadísticas y exportación**, cerrar/reabrir, asignaciones docentes, moderación del foro |
| **Superadmin** | Todas | Todas | Usuarios, catálogos y permisos |

Las reglas viven en la base de datos, en `fn_puede_ver_plan`, `fn_puede_editar_plan` y `fn_puede_gestionar_plan`. Así la app y cualquier otro cliente aplican exactamente las mismas reglas.

## Pantallas

- **Inicio de sesión:** siempre en rojo Ibero y blanco, sin importar el tema de nadie. Valida correo y contraseña (bcrypt) contra la base y da la bienvenida según el rol. El nombre de la institución y del área se cambian en `.env` (`INSTITUCION`, `AREA`).
- **¿Olvidaste tu contraseña?:** envía por correo un enlace que caduca (30 min), sirve una sola vez y anula los anteriores.
  - La respuesta es igual exista o no el correo, para no revelar qué cuentas existen.
  - Límites: 3 solicitudes por cuenta y 10 por dirección IP cada hora.
  - Al cambiarla se cierran todas las sesiones del usuario y se le avisa por correo.
  - El superadministrador también puede enviar el enlace desde la ficha del usuario.
  - Requiere configurar el correo SMTP en `.env`. Sin esa configuración, el enlace se escribe en el registro del servidor.
- **Ayuda y guía de llenado** (`/ayuda`): qué escribir en cada sección, con ejemplos, y cómo usar el sistema según el rol. En el editor, cada sección tiene además un desplegable «¿Cómo llenarla?».
- **Apariencia** (cada usuario): temas Rojo Ibero (por defecto), Blanco y rojo, Azul marino, Verde, Morado, Grafito o «Mi color» (cualquier color; el texto de los botones se ajusta solo para que se lea bien). Modo claro, oscuro o según el dispositivo. Se guarda en la cuenta del usuario (`usuarios.tema`, `color_personal`, `modo`).
- **Inicio:** cambia según el rol.
  - Maestro: sus guías con porcentaje de avance, la **cadena de seriación completa** de cada materia que imparte (línea de tiempo con todas las anteriores y posteriores y sus guías), mensajes y foro.
  - Supervisores: indicadores, guías con menor avance y botón de «Mensaje» directo.
- **Editor de guía:** los datos del maestro, la clave de profesor, la materia y su clave y el grupo vienen fijos de la base, con candado. El **periodo escolar se elige de una lista**, no se escribe. Todo lo demás es editable:
  - objetivo
  - competencias
  - unidades
  - actividades planeadas (con fecha)
  - fechas de exámenes
  - proyectos
  - criterios de evaluación (avisa si no suman 100 %)
  - bibliografía
  - observaciones

  Cada guardado crea una versión inmutable.
- **Guías de estudio:** lista con filtros por periodo, academia, estado y búsqueda.
- **Mensajes:** chat uno a uno al estilo WhatsApp. Se actualiza solo cada 4 segundos, avisa de mensajes no leídos en el menú y se envía con Enter.
- **Foro docente:** categorías (Tips, Feedback, Inquietudes, Ideas, General). Permite publicar temas y respuestas, marcar respuestas con «Me sirve» y editar o borrar lo propio. Los moderadores pueden fijar, cerrar y borrar temas.
- **Estadísticas** (admin), con filtros por periodo, academia y coordinación:
  - estado de las guías por academia
  - promedios (unidades, horas, exámenes…)
  - exámenes por semana del periodo y días con varios exámenes, para detectar choques
  - secciones capturadas
  - criterios de evaluación más usados
  - temas más mencionados
  - guías que requieren seguimiento
- **Exportación automática:** CSV (se abre en Excel) con el resumen por guía y un archivo por sección (actividades, exámenes, proyectos…), más un JSON con todo el contenido.

## Identidad institucional

- **Rojo Ibero:** `#E20134`, medido en los logos oficiales (variable `--ibero` en `app/static/estilos.css`). Si la universidad les da el código oficial, solo se cambia ahí.
- **Logos** en `app/static/`:
  - `escudo_blanco.png`: escudo completo, en blanco y sin fondo, para fondos rojos (inicio de sesión).
  - `ibero_rojo.png` / `ibero_blanco.png`: logotipo «IBERO Ciudad de México». En la barra lateral se usa como máscara, así toma el color del tema: blanco sobre rojo u oscuro, rojo sobre blanco.
  - `favicon.png`, `favicon-32.png`, `apple-touch-icon.png`: escudo sobre rojo, para la pestaña del navegador y el celular.
- Los logos se recortaron de imágenes de baja resolución. Si la universidad tiene versiones en SVG o PNG de alta resolución, basta con reemplazar los archivos con el mismo nombre.

## Estructura

```
planes_trabajo/
├── sql/
│   ├── 00_reiniciar_desarrollo.sql  Borra la base (SOLO desarrollo)
│   ├── 01_esquema.sql               Estructura, funciones, roles y permisos (servidor real)
│   └── 02_datos_prueba.sql          Datos de ejemplo y 23 pruebas de permisos (SOLO desarrollo)
├── app/
│   ├── esquema.py              Campos del formulario de la guía (formulario, validación, estadísticas y exportación)
│   ├── auth.py                 Login/logout, sesiones, permisos y CSRF
│   ├── planes.py               Guías: consultar, editar, versiones, cerrar/reabrir, retroalimentación, seriación
│   ├── mensajes.py             Mensajes directos
│   ├── foro.py                 Foro docente
│   ├── estadisticas.py         Tablero y exportaciones
│   ├── apariencia.py           Temas de color y modo oscuro por usuario
│   ├── recuperacion.py         «¿Olvidaste tu contraseña?» (enlaces por correo)
│   ├── correo.py               Envío de correos por SMTP
│   ├── ayuda.py                Página de ayuda y guía de llenado
│   ├── catalogos.py            CRUD de usuarios, academias, coordinaciones, carreras, materias, grupos…
│   ├── db.py, config.py        Conexión a MySQL y configuración
│   ├── templates/              Front end (HTML)
│   └── static/                 CSS y JavaScript
├── scripts/
│   ├── crear_admin.py          Crea el primer superadministrador (servidor real)
│   ├── cargar_demo.py          Datos de demostración (guías, mensajes, foro)
│   └── asignar_password.py     Asignar contraseñas desde la terminal
├── tests/prueba_integral.py    188 pruebas de punta a punta (sobre la base de demostración)
├── deploy/                     systemd, nginx y respaldos para el servidor
├── docs/INSTALACION_SERVIDOR.md  Guía paso a paso para publicar el sistema
├── prototipo/                 Prototipo funcional en un solo HTML (sin servidor), para presentaciones
├── run.py                      Arranque en desarrollo
└── wsgi.py                     Arranque en producción (gunicorn / waitress)
```

**Para agregar un campo al formulario de la guía** basta con agregarlo en `app/esquema.py`, con sus instrucciones de llenado en `GUIA_LLENADO`. El formulario, la validación, la vista, la ayuda, las estadísticas y los CSV se actualizan solos.

## Prototipo para presentaciones

[`prototipo/Prototipo-Guias-de-Estudio.html`](prototipo/Prototipo-Guias-de-Estudio.html) es una demostración funcional del sistema que se abre con doble clic, sin servidor ni base de datos. Detalles en [prototipo/README.md](prototipo/README.md).

## Instalación para desarrollo

> Para publicarlo en el servidor de la universidad, sigue [docs/INSTALACION_SERVIDOR.md](docs/INSTALACION_SERVIDOR.md).

```bash
# 1) Base de datos con datos de prueba (incluye 23 pruebas de permisos al final)
mysql -u root -p < sql/00_reiniciar_desarrollo.sql
mysql -u root -p < sql/01_esquema.sql
mysql -u root -p < sql/02_datos_prueba.sql

# 2) Usuario de MySQL para la app, con permisos mínimos
mysql -u root -p -e "CREATE USER 'planes_app'@'localhost' IDENTIFIED BY 'una-contraseña-segura';
  GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON planes_trabajo_db.* TO 'planes_app'@'localhost';"

# 3) Dependencias de Python
python -m venv .venv
source .venv/bin/activate          # En Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 4) Configuración
cp .env.example .env               # editar DB_USER, DB_PASSWORD y SECRET_KEY

# 5) Datos de demostración y contraseñas (Prueba123 para todos)
python scripts/cargar_demo.py
#    o, solo las contraseñas:  python scripts/asignar_password.py --pendientes Prueba123

# 6) Arrancar
python run.py                      # http://localhost:5000

# 7) (Opcional) Pruebas de punta a punta; deben terminar con «FALLAS: 0»
python tests/prueba_integral.py
```

### Usuarios de prueba (contraseña `Prueba123`)

| Correo | Rol | Para probar |
|---|---|---|
| juan@universidad.edu | Maestro (Programación Aplicada) | Editar su guía; ver toda la cadena: Fundamentos → **Aplicada** → POO → Web |
| laura@universidad.edu | Maestra (Fundamentos de Programación) | Ver Aplicada, POO y Web (1, 2 y 3 materias después) |
| maria@universidad.edu | Maestra (Cálculo y Física) | No ve las guías de programación |
| coordinador@universidad.edu | Coordinadora de Sistemas | Seguimiento de ISC, mensajes, cerrar guías |
| coordinador.ele@universidad.edu | Coordinadora de Electrónica | Ve Cálculo y Ética (están en IE), pero no Programación |
| jefe.cb@universidad.edu | Jefe de academia de Ciencias Básicas | Solo Cálculo y Física |
| jefe.pro@universidad.edu | Jefa de academia de Programación | Solo las materias de programación |
| admin@universidad.edu | Administrador | Estadísticas y exportación |
| superadmin@universidad.edu | Superadmin | Catálogos, usuarios y permisos |

## API JSON

Usa la misma sesión que las páginas. En POST, PUT, PATCH y DELETE hay que enviar el encabezado `X-CSRF-Token`.

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/api/yo` | Usuario actual, rol y permisos |
| GET | `/api/planes` · `/api/planes/<id>` | Guías visibles / una guía |
| PUT | `/api/planes/<id>` | Guardar: `{"periodo_id": 2, "contenido": {...}, "comentario": ""}` |
| POST | `/api/planes/<id>/cerrar` · `/reabrir` | Cerrar o reabrir |
| GET | `/api/planes/<id>/versiones[/<n>]` · `/seriadas` | Historial y cadena de seriación completa |
| GET/POST/PATCH/DELETE | `/api/planes/<id>/retroalimentaciones[/<rid>]` | Retroalimentación |
| GET | `/api/esquema` | Definición del formulario de la guía, con instrucciones de llenado |
| POST | `/api/usuarios/<id>/enviar-recuperacion` | (superadmin) Enviar enlace para restablecer la contraseña |
| GET | `/api/mensajes/conversaciones` · `/contactos` · `/no-leidos` | Bandeja de mensajes |
| GET/POST | `/api/mensajes/<usuario_id>[?despues=<id>]` | Leer o enviar mensajes |
| GET | `/api/foro/temas[/<id>]` | Temas del foro |
| DELETE | `/api/foro/temas/<id>` · `/api/foro/respuestas/<id>` | Borrar tema o respuesta |
| POST | `/api/foro/respuestas/<id>/voto` | Marcar o desmarcar «Me sirve» |
| GET/POST/PUT/DELETE | `/api/<catálogo>[/<llave>]` | CRUD de catálogos |

Los catálogos son: `usuarios`, `academias`, `jefes-academia`, `coordinaciones`, `coordinadores`, `carreras`, `materias`, `plan-estudios`, `seriacion`, `periodos`, `grupos` y `asignaciones`.

## Publicar en el servidor

Todo el procedimiento (base de datos, `.env`, correo, primer administrador, gunicorn, nginx, HTTPS, respaldos y Windows Server) está en **[docs/INSTALACION_SERVIDOR.md](docs/INSTALACION_SERVIDOR.md)**. En resumen:

- En el servidor solo se carga `sql/01_esquema.sql`. Nunca se cargan los archivos `00` ni `02`.
- El primer usuario se crea con `python scripts/crear_admin.py`.
- Hay que cambiar `SECRET_KEY`, configurar el SMTP y poner `COOKIE_SEGURA=1`, `DETRAS_DE_PROXY=1` y `URL_BASE`.
