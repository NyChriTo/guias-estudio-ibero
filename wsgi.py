"""Punto de entrada para servidores de producción.

  Linux:    gunicorn --workers 3 --bind 127.0.0.1:8000 wsgi:app
  Windows:  waitress-serve --listen=127.0.0.1:8000 wsgi:app
"""
from app import create_app

app = create_app()
