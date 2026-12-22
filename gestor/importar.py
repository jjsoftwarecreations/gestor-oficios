"""Carga de tareas desde un Excel con las hojas SEMANALES y MENSUALES.

Los encabezados van en la primera fila y se buscan por nombre, sin importar el
orden ni los acentos. El día puede escribirse una sola vez por grupo: las filas
siguientes lo heredan.
"""

from io import BytesIO

from openpyxl import load_workbook

from .alertas import leer_hora
from .datos import DIAS, simple

COLUMNAS = {"dia": "dia", "actividad": "actividad", "hora": "hora_maxima", "plazo": "plazo_revision",
            "encargado": "encargado", "alterno": "encargado_alterno", "referencia": "referencia",
            "medio": "medio"}
DIA_POR_NOMBRE = {simple(d): d for d in DIAS}


def _texto(valor):
    if hasattr(valor, "strftime"):  # Excel entrega las horas como hora, no como texto
        return valor.strftime("%H:%M")
    return str(valor).strip() if valor is not None else ""


def leer(contenido):
    """Devuelve las tareas del Excel, o lanza ValueError si no tiene el formato."""
    try:
        libro = load_workbook(BytesIO(contenido), read_only=True, data_only=True)
    except Exception as error:
        raise ValueError("el archivo no es un Excel válido (.xlsx)") from error

    hojas = {simple(h.title): h for h in libro.worksheets}
    if not hojas.keys() & {"semanales", "mensuales"}:
        raise ValueError("el Excel debe tener una hoja llamada SEMANALES o MENSUALES")

    tareas = []
    for nombre, tipo in (("semanales", "SEMANAL"), ("mensuales", "MENSUAL")):
        if nombre in hojas:
            tareas += _leer_hoja(hojas[nombre], tipo)
    return tareas


def _leer_hoja(hoja, tipo):
    filas = hoja.iter_rows(values_only=True)
    posiciones = {COLUMNAS[simple(t)]: i for i, t in enumerate(next(filas, ())) if simple(t) in COLUMNAS}
    if not {"dia", "actividad"} <= posiciones.keys():
        raise ValueError(f"a la hoja {hoja.title} le faltan las columnas Día y Actividad")

    tareas, dia = [], None
    for numero, fila in enumerate(filas, start=2):
        d = {campo: _texto(fila[i]) if i < len(fila) else "" for campo, i in posiciones.items()}
        escrito = d.pop("dia")
        if escrito:
            dia = _leer_dia(escrito, tipo)
            if dia is None:
                raise ValueError(f"no entiendo el día «{escrito}» en la fila {numero} de {hoja.title}")
        if not d["actividad"]:
            continue
        hora = leer_hora(d.get("hora_maxima"))
        d.update(tipo=tipo, hora_maxima=f"{hora:%H:%M}" if hora else None,
                 dia_semana=dia if tipo == "SEMANAL" else None, dia_mes=dia if tipo == "MENSUAL" else None)
        tareas.append(d)
    return tareas


def _leer_dia(escrito, tipo):
    if tipo == "SEMANAL":
        return DIA_POR_NOMBRE.get(simple(escrito))
    return int(escrito) if escrito.isdigit() and 1 <= int(escrito) <= 31 else None


def importar(contenido, bd):
    """Guarda las tareas nuevas. Devuelve cuántas creó y cuántas ya existían."""
    creadas = repetidas = 0
    for tarea in leer(contenido):
        if bd.existe_tarea(tarea):
            repetidas += 1
        else:
            bd.guardar_tarea(tarea)
            creadas += 1
    return creadas, repetidas
