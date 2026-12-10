"""GotaTec - Sistema de reportes de baños."""
import io
import logging
import os
import smtplib
import threading
import time
from collections import defaultdict, deque
from email.message import EmailMessage

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from PIL import Image, ImageOps, UnidentifiedImageError

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB máximo
logging.basicConfig(level=logging.INFO)

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
MAIL_TO = os.getenv("MAIL_TO", "")

# Límite simple anti-spam: 5 reportes cada 10 minutos por dispositivo
LIMITE, VENTANA = 5, 600
_intentos = defaultdict(deque)


def excedio_limite(ip: str) -> bool:
    ahora = time.time()
    cola = _intentos[ip]
    while cola and ahora - cola[0] > VENTANA:
        cola.popleft()
    if len(cola) >= LIMITE:
        return True
    cola.append(ahora)
    return False


def procesar_foto(archivo) -> bytes:
    """Valida que sea imagen real, corrige rotación y la comprime."""
    img = Image.open(archivo)
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((1600, 1600))
    salida = io.BytesIO()
    img.save(salida, "JPEG", quality=82, optimize=True)
    return salida.getvalue()


def enviar_correo(descripcion: str, lugar: str, foto: bytes) -> None:
    try:
        msg = EmailMessage()
        asunto = "GotaTec: nuevo reporte de baño"
        if lugar:
            asunto += f" ({lugar})"
        msg["Subject"] = asunto
        msg["From"] = SMTP_USER
        msg["To"] = MAIL_TO
        fecha = time.strftime("%d/%m/%Y %H:%M")
        msg.set_content(
            f"Nuevo reporte recibido por GotaTec\n\n"
            f"Fecha: {fecha}\n"
            f"Ubicación: {lugar or 'No especificada'}\n\n"
            f"Descripción:\n{descripcion}\n\n"
            f"La foto va adjunta."
        )
        msg.add_attachment(
            foto, maintype="image", subtype="jpeg", filename="evidencia.jpg"
        )
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as s:
            s.starttls()
            s.login(SMTP_USER, SMTP_PASS)
            s.send_message(msg)
        app.logger.info("Reporte enviado (%s)", lugar or "sin lugar")
    except Exception:
        app.logger.exception("No se pudo enviar el correo")


@app.get("/")
def inicio():
    lugar = request.args.get("lugar", "").strip()[:60]
    return render_template("index.html", lugar=lugar)


@app.post("/enviar")
def enviar():
    # Campo trampa para bots: las personas no lo ven ni lo llenan
    if request.form.get("web"):
        return jsonify(ok=True)

    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0]
    if excedio_limite(ip):
        return jsonify(ok=False, error="Enviaste varios reportes seguidos. Intenta en unos minutos."), 429

    descripcion = request.form.get("descripcion", "").strip()
    lugar = request.form.get("lugar", "").strip()[:60]
    archivo = request.files.get("foto")

    if len(descripcion) < 5:
        return jsonify(ok=False, error="Describe el problema con al menos unas palabras."), 400
    if len(descripcion) > 1000:
        return jsonify(ok=False, error="La descripción es muy larga (máximo 1000 caracteres)."), 400
    if not archivo or not archivo.filename:
        return jsonify(ok=False, error="Agrega una foto como evidencia."), 400

    try:
        foto = procesar_foto(archivo)
    except (UnidentifiedImageError, OSError):
        return jsonify(ok=False, error="Ese archivo no parece una foto válida."), 400

    # Se envía en segundo plano para que la persona no espere
    threading.Thread(target=enviar_correo, args=(descripcion, lugar, foto), daemon=True).start()
    return jsonify(ok=True)


@app.errorhandler(413)
def muy_grande(_):
    return jsonify(ok=False, error="La foto pesa demasiado. Intenta con otra."), 413


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
