"""Página de ayuda: guía de llenado de la guía de estudio y uso del sistema por rol."""
from flask import Blueprint, render_template

from . import esquema
from .auth import login_requerido

bp = Blueprint("ayuda", __name__)


@bp.route("/ayuda")
@login_requerido
def pagina():
    return render_template("ayuda.html", ESQUEMA=esquema.ESQUEMA)
