# GotaTec 💧 – Reportes de baños

## 1. Instalar
```bash
pip install -r requirements.txt
cp .env.example .env     # y llena tus datos (correo emisor, contraseña de app, correo destino)
```

## 2. Probar en tu computadora
```bash
python app.py            # abre http://localhost:5000
```

## 3. Publicarla (necesaria para que el QR funcione desde los celulares)
Sube la carpeta a un hosting con Python (Render, Railway, PythonAnywhere, un VPS...).
- Comando de inicio: `gunicorn app:app`
- Variables de entorno: las mismas del archivo `.env`
- Debe tener HTTPS (estos servicios lo incluyen).

## 4. Crear los QR
```bash
python make_qr.py https://tu-dominio.com                        # QR general
python make_qr.py https://tu-dominio.com "Edificio A - Hombres"  # QR por baño
```
Con un QR por baño, el correo te dirá de qué baño viene cada reporte.

## Notas
- Gmail: activa la verificación en 2 pasos y crea una "contraseña de aplicación".
- Anti-spam incluido: máximo 5 reportes cada 10 min por dispositivo.
- Las fotos se comprimen en el celular, así que el envío es rápido.
