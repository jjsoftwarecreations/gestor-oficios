"""Gestor de Oficios: registro, decisiones y vencimientos de documentos."""

import json
import secrets
from pathlib import Path

from flask import Flask, render_template

from . import archivos, datos, vistas


def crear_app(carpeta):
    """Arma la aplicación. Todo lo que se guarda queda dentro de «carpeta»."""
    carpeta = Path(carpeta).resolve()
    app = Flask(__name__)
    app.config.update(
        CARPETA=carpeta,
        BASE=carpeta / "oficios.db",
        RESPONSABLE=leer_responsable(carpeta / "config.json"),
        SECRET_KEY=secrets.token_hex(),  # solo protege los avisos de la pantalla
        MAX_CONTENT_LENGTH=4 * archivos.MAXIMO,
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    datos.preparar(app.config["BASE"])
    app.register_blueprint(vistas.bp)

    @app.errorhandler(404)
    def no_encontrado(_):
        return render_template("error.html", titulo="No encontrado",
                               mensaje="Lo que buscas no existe o fue eliminado."), 404

    @app.errorhandler(413)
    def muy_grande(_):
        return render_template("error.html", titulo="Archivo muy grande",
                               mensaje="Cada archivo puede pesar hasta 50 MB."), 413

    return app


def leer_responsable(ruta):
    """El nombre se cambia en config.json, que se crea la primera vez."""
    if not ruta.exists():
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text('{\n  "usuario_responsable": "Responsable"\n}\n', encoding="utf-8")
    try:
        return json.loads(ruta.read_text(encoding="utf-8-sig"))["usuario_responsable"]
    except (ValueError, KeyError, TypeError):
        return "Responsable"
