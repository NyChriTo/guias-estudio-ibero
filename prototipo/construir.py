"""Arma el prototipo funcional en un solo archivo HTML.

Junta los estilos reales del sistema (app/static/estilos.css), los logos y
el código de prototipo/fuentes/ en prototipo/Prototipo-Guias-de-Estudio.html,
que se abre con doble clic y funciona sin internet.

Uso (desde la raíz del repositorio):
  python prototipo/construir.py
"""
import base64
import pathlib

AQUI = pathlib.Path(__file__).resolve().parent
ESTATICOS = AQUI.parent / "app" / "static"
FUENTES = AQUI / "fuentes"


def uri(nombre, tipo="image/png"):
    return f"data:{tipo};base64," + base64.b64encode((ESTATICOS / nombre).read_bytes()).decode()


def main():
    css = (ESTATICOS / "estilos.css").read_text(encoding="utf-8")
    css = css.replace('url("ibero_blanco.png")', f'url("{uri("ibero_blanco.png")}")')
    css += "\n" + (FUENTES / "extra.css").read_text(encoding="utf-8")
    js = (f"const IMG = {{escudo: '{uri('escudo_blanco.png')}', iberoRojo: '{uri('ibero_rojo.png')}'}};\n"
          + (FUENTES / "datos.js").read_text(encoding="utf-8") + "\n"
          + (FUENTES / "app.js").read_text(encoding="utf-8"))
    html = f"""<!doctype html>
<html lang="es" data-tema="ibero" data-modo="claro">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Prototipo Guías de Estudio</title>
<link rel="icon" href="{uri('favicon-32.png')}">
<style>
{css}
</style>
</head>
<body>
<div id="app"></div>
<div id="banda" class="banda" aria-label="Controles del prototipo"></div>
<script>
{js}
</script>
</body>
</html>
"""
    salida = AQUI / "Prototipo-Guias-de-Estudio.html"
    salida.write_text(html, encoding="utf-8")
    print(f"Listo: {salida} ({len(html) // 1024} KB)")


if __name__ == "__main__":
    main()
