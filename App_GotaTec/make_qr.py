"""Genera códigos QR para GotaTec.

Uso:
  python make_qr.py https://tu-dominio.com                       -> qr_general.png
  python make_qr.py https://tu-dominio.com "Edificio A - Hombres" -> qr_edificio-a-hombres.png
"""
import re
import sys
from urllib.parse import quote

import qrcode

if len(sys.argv) < 2:
    sys.exit(__doc__)

url = sys.argv[1].rstrip("/")
lugar = sys.argv[2] if len(sys.argv) > 2 else ""
if lugar:
    url += "/?lugar=" + quote(lugar)
    nombre = "qr_" + re.sub(r"[^a-z0-9]+", "-", lugar.lower()).strip("-") + ".png"
else:
    nombre = "qr_general.png"

qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=14, border=3)
qr.add_data(url)
qr.make(fit=True)
qr.make_image(fill_color="#0A4F7C", back_color="white").save(nombre)
print(f"Listo: {nombre}\nApunta a: {url}")
