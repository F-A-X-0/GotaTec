"""Genera códigos QR para GotaTec en la carpeta qr/.

Uso:
  python make_qr.py https://gotatec.onrender.com                     -> qr/qr_general.png
  python make_qr.py https://gotatec.onrender.com "ED T - Hombres"
  python make_qr.py https://gotatec.onrender.com "ED T - Mujeres"
  python make_qr.py https://gotatec.onrender.com "ED E - Hombres"
  python make_qr.py https://gotatec.onrender.com "ED E - Mujeres"
  python make_qr.py https://gotatec.onrender.com "ED W - Hombres"
  python make_qr.py https://gotatec.onrender.com "ED W - Mujeres"
"""
from pathlib import Path
import re
import sys
from urllib.parse import quote

import qrcode

if len(sys.argv) < 2:
    sys.exit(__doc__)

url = sys.argv[1].rstrip("/")
lugar = sys.argv[2] if len(sys.argv) > 2 else ""

carpeta_qr = Path(__file__).resolve().parent / "qr"
carpeta_qr.mkdir(parents=True, exist_ok=True)

if lugar:
    url += "/?lugar=" + quote(lugar)
    nombre = "qr_" + re.sub(r"[^a-z0-9]+", "-", lugar.lower()).strip("-") + ".png"
else:
    nombre = "qr_general.png"

salida = carpeta_qr / nombre

qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=14, border=3)
qr.add_data(url)
qr.make(fit=True)
qr.make_image(fill_color="#0A4F7C", back_color="white").save(salida)
print(f"Listo: {salida}\nApunta a: {url}")
