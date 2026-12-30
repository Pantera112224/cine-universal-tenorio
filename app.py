"""Punto de entrada: Vercel usa `app`; en tu computadora, python app.py"""
import os

from cineapp import create_app

app = create_app()

if __name__ == "__main__":
    # 127.0.0.1: solo se puede abrir desde este equipo.
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), threaded=True)
