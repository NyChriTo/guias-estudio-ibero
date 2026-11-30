"""Apariencia personal: cada usuario elige su tema de color y el modo
claro / oscuro. Se guarda en usuarios.tema, usuarios.color_personal y
usuarios.modo, así que lo conserva en cualquier computadora.

La pantalla de inicio de sesión NO usa esto: siempre es rojo Ibero y blanco.
"""
import re

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from .auth import login_requerido
from .db import auditar, ejecutar

bp = Blueprint("apariencia", __name__)

# clave -> (nombre, color principal, color de la barra lateral para la muestra)
TEMAS = {
    "ibero": ("Rojo Ibero", "#e20134", "#e20134"),
    "ibero-claro": ("Blanco y rojo", "#e20134", "#ffffff"),
    "azul": ("Azul marino", "#1d4e89", "#0f2a4a"),
    "verde": ("Verde", "#0f7b4a", "#0b3b26"),
    "morado": ("Morado", "#6a3fb5", "#2a1a4d"),
    "grafito": ("Grafito", "#3a4a5f", "#151a21"),
    "personalizado": ("Mi color", None, None),
}
MODOS = {"claro": "Claro", "oscuro": "Oscuro", "sistema": "Según mi dispositivo"}
POR_DEFECTO = {"tema": "ibero", "modo": "claro", "estilo": ""}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _luminancia(hex_color):
    canales = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lineal = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * lineal[0] + 0.7152 * lineal[1] + 0.0722 * lineal[2]


def texto_sobre(hex_color):
    """Blanco o casi negro, el que tenga mejor contraste sobre el color."""
    lum = _luminancia(hex_color)
    contraste_blanco = 1.05 / (lum + 0.05)
    contraste_negro = (lum + 0.05) / 0.0625  # contra #1a1d23 aprox.
    return "#ffffff" if contraste_blanco >= contraste_negro else "#1a1d23"


def de_usuario(usuario):
    """Atributos para <html>: data-tema, data-modo y estilo en línea (color personal)."""
    if not usuario:
        return POR_DEFECTO
    tema = usuario.get("tema") if usuario.get("tema") in TEMAS else "ibero"
    modo = usuario.get("modo") if usuario.get("modo") in MODOS else "claro"
    estilo = ""
    color = usuario.get("color_personal")
    if tema == "personalizado" and color and HEX.match(color):
        estilo = f"--primario: {color}; --sobre-primario: {texto_sobre(color)};"
    elif tema == "personalizado":
        tema = "ibero"
    return {"tema": tema, "modo": modo, "estilo": estilo}


@bp.route("/perfil/apariencia", methods=["GET", "POST"])
@login_requerido
def editar():
    if request.method == "POST":
        tema = request.form.get("tema", "ibero")
        modo = request.form.get("modo", "claro")
        color = (request.form.get("color_personal") or "").strip()
        if tema not in TEMAS or modo not in MODOS:
            flash("Opción de tema no válida.", "error")
        elif tema == "personalizado" and not HEX.match(color):
            flash("Elige un color válido para tu tema personalizado.", "error")
        else:
            ejecutar("UPDATE usuarios SET tema = %s, modo = %s, color_personal = %s WHERE id = %s",
                     (tema, modo, color.lower() if HEX.match(color) else None, g.usuario["id"]))
            auditar("actualizar", "usuarios", g.usuario["id"], "Cambio de apariencia",
                    {"tema": tema, "modo": modo})
            flash("Apariencia guardada.", "ok")
            return redirect(url_for("apariencia.editar"))
    return render_template("apariencia.html", temas=TEMAS, modos=MODOS,
                           actual=de_usuario(g.usuario), color=g.usuario.get("color_personal") or "#e20134")
