# Prototipo funcional

`Prototipo-Guias-de-Estudio.html` es una versión de demostración del sistema que **no necesita servidor ni base de datos**: se abre con doble clic en cualquier navegador y funciona sin internet. Sirve para presentar el proyecto y para que maestros y coordinación lo prueben antes de instalarlo.

Usa la misma interfaz, los mismos colores y los mismos logos que el sistema real, con datos de demostración:

- Inicio de sesión (con entrada rápida por rol) y recuperación de contraseña.
- Inicio de cada rol: maestro, coordinador, jefe de academia y administrador.
- Editor de la guía con «¿Cómo llenarla?», validaciones y versiones.
- Cadena de seriación, retroalimentación, y cerrar o reabrir guías.
- Mensajes (con respuestas simuladas), foro, estadísticas y apariencia.

Lo que se captura se guarda solo en el navegador de quien lo usa. El botón **«Reiniciar datos»** de la banda inferior regresa todo a los datos de demostración.

## Modificarlo

El código está en `fuentes/`:

| Archivo | Contenido |
|---|---|
| `datos.js` | Usuarios, materias, seriación, guías, mensajes y foro de demostración, más la definición del formulario (igual a `app/esquema.py`) |
| `app.js` | Reglas de acceso, pantallas y comportamiento |
| `extra.css` | Estilos propios del prototipo (banda inferior, entrada rápida, ventana de exportación) |

Los estilos generales y los logos se toman de `app/static/`, así que un cambio de diseño en el sistema también llega al prototipo. Después de editar, regenera el archivo:

```bash
python prototipo/construir.py
```
