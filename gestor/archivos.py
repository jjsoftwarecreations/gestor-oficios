"""Documentos adjuntos y copias de seguridad en el disco."""

import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

EXTENSIONES = {"pdf", "doc", "docx", "xls", "xlsx", "jpg", "jpeg", "png", "txt"}
MAXIMO = 50 * 1024 * 1024


def extension(archivo):
    """Devuelve la extensión, o lanza ValueError si el tipo no se admite."""
    tipo = Path(archivo.filename).suffix.lower().lstrip(".")
    if tipo not in EXTENSIONES:
        raise ValueError(f"no se admite el archivo «{archivo.filename}»")
    return tipo


def carpeta_de(oficio):
    """Datos/Documentos/2026/OF-2026-001"""
    return Path("Datos", "Documentos", oficio["codigo_oficio"].split("-")[1], oficio["codigo_oficio"])


def guardar(archivo, base, oficio, nombre):
    """Guarda un archivo con nombre propio y devuelve los datos que se registran."""
    tipo = extension(archivo)
    # Se mide antes de escribir: si no cabe, el archivo anterior sigue intacto.
    archivo.stream.seek(0, 2)
    tamano = archivo.stream.tell()
    archivo.stream.seek(0)
    if tamano > MAXIMO:
        raise ValueError(f"«{archivo.filename}» pesa más de 50 MB")
    relativa = carpeta_de(oficio) / f"{nombre}.{tipo}"
    destino = base / relativa
    destino.parent.mkdir(parents=True, exist_ok=True)
    archivo.save(destino)
    return {"nombre": Path(archivo.filename).name, "ruta": relativa.as_posix(), "tipo": tipo,
            "kb": max(1, tamano // 1024)}


def respaldar(base, conservar=20):
    """Copia la base una vez al día y conserva las últimas copias."""
    carpeta = base.parent / "Datos" / "Backups"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"auto_{date.today()}.db"
    if not destino.exists():
        # La copia de SQLite queda completa aunque la base esté en uso.
        with closing(sqlite3.connect(base)) as origen, closing(sqlite3.connect(destino)) as copia:
            origen.backup(copia)
    for vieja in sorted(carpeta.glob("auto_*.db"))[:-conservar]:
        vieja.unlink()
    return destino
