"""Abre el programa en su propia ventana, con los datos junto al ejecutable."""

import sys
import threading
import webbrowser
from pathlib import Path

from werkzeug.serving import make_server

from gestor import archivos, crear_app


def carpeta_de_datos():
    """La carpeta del .exe, o la del proyecto si se corre con Python."""
    return Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent


def main():
    app = crear_app(carpeta_de_datos())
    archivos.respaldar(app.config["BASE"])
    servidor = make_server("127.0.0.1", 0, app, threaded=True)  # 0: cualquier puerto libre
    direccion = f"http://127.0.0.1:{servidor.server_port}/"
    try:
        import webview
    except ImportError:
        print(f"Abierto en el navegador: {direccion}  (Ctrl+C para cerrar)")
        webbrowser.open(direccion)
        servidor.serve_forever()
        return
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.create_window("Gestor de Oficios", direccion, width=1300, height=850, min_size=(900, 600))
    webview.start()


if __name__ == "__main__":
    main()
