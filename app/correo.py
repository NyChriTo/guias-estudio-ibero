"""Envío de correos por SMTP (por ejemplo, el servidor de correo de la universidad).

Configuración en .env:
  SMTP_HOST, SMTP_PORT (587), SMTP_USUARIO, SMTP_PASSWORD,
  SMTP_REMITENTE ("Guías de Estudio <guias@ibero.mx>"), SMTP_TLS (1 = STARTTLS, ssl = SSL directo)

Si SMTP_HOST está vacío (desarrollo), el correo NO se envía: se escribe en el
registro del servidor para poder probar el flujo sin servidor de correo.
"""
import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app


def enviar(destinatario, asunto, texto, html=None):
    cfg = current_app.config
    if current_app.testing:
        current_app.extensions.setdefault("correos_enviados", []).append(
            {"para": destinatario, "asunto": asunto, "texto": texto})
        return True
    if not cfg.get("SMTP_HOST"):
        current_app.logger.warning("SMTP no configurado. Correo NO enviado a %s.\nAsunto: %s\n%s",
                                   destinatario, asunto, texto)
        return False

    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = cfg["SMTP_REMITENTE"]
    msg["To"] = destinatario
    msg.set_content(texto)
    if html:
        msg.add_alternative(html, subtype="html")

    try:
        contexto = ssl.create_default_context()
        if cfg["SMTP_TLS"] == "ssl":
            servidor = smtplib.SMTP_SSL(cfg["SMTP_HOST"], cfg["SMTP_PORT"], context=contexto, timeout=15)
        else:
            servidor = smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=15)
            if cfg["SMTP_TLS"] == "1":
                servidor.starttls(context=contexto)
        with servidor:
            if cfg.get("SMTP_USUARIO"):
                servidor.login(cfg["SMTP_USUARIO"], cfg["SMTP_PASSWORD"])
            servidor.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException):
        current_app.logger.exception("No se pudo enviar el correo a %s", destinatario)
        return False
