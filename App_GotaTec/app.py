"""GotaTec - Sistema de reportes de baños."""
import base64
import io
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from PIL import Image, ImageOps, UnidentifiedImageError

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB máximo
logging.basicConfig(level=logging.INFO)

# Se leen desde variables de entorno (Render o .env)
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
MAIL_FROM = os.getenv("MAIL_FROM", "").strip()
MAIL_TO = os.getenv("MAIL_TO", "").strip()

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
        if not BREVO_API_KEY or not MAIL_FROM or not MAIL_TO:
            raise ValueError("Faltan variables de entorno BREVO_API_KEY, MAIL_FROM o MAIL_TO")

        asunto = "GotaTec: nuevo reporte de baño"
        if lugar:
            asunto += f" ({lugar})"

        fecha = time.strftime("%d/%m/%Y %H:%M")
        cuerpo = (
            f"Nuevo reporte recibido por GotaTec\n\n"
            f"Fecha: {fecha}\n"
            f"Ubicación: {lugar or 'No especificada'}\n\n"
            f"Descripción:\n{descripcion}\n\n"
            f"La foto va adjunta."
        )

        payload = {
            "sender": {"name": "GotaTec", "email": MAIL_FROM},
            "to": [{"email": MAIL_TO}],
            "subject": asunto,
            "textContent": cuerpo,
        }

        if foto:
            payload["attachment"] = [
                {
                    "content": base64.b64encode(foto).decode("utf-8"),
                    "name": "evidencia.jpg",
                }
            ]

        datos = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=datos,
            headers={
                "accept": "application/json",
                "api-key": BREVO_API_KEY,
                "content-type": "application/json",
            },
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=20) as resp:
            app.logger.info("Reporte enviado (%s) - HTTP %s", lugar or "sin lugar", resp.status)
    except urllib.error.HTTPError as e:
        detalle = e.read().decode("utf-8", errors="ignore")
        app.logger.error("Error HTTP Brevo %s: %s", e.code, detalle)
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
