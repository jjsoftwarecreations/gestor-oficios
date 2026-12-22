"""Qué tan urgente es cada oficio y cada tarea, según la fecha de hoy.

Se calcula al abrir la página: no hace falta un proceso en segundo plano.
"""

import calendar
from collections import Counter
from datetime import date, datetime, time, timedelta

from .datos import CERRADOS, DIAS

NIVELES = {"VENCIDO": "Vencido", "CRITICO": "Crítico", "PROXIMO": "Próximo",
           "GESTIONADO": "Gestionado", "OK": "En plazo"}
NIVELES_TAREA = {"VENCIDO": "Sin cumplir", "HOY": "Vence hoy", "PROXIMO": "Próxima",
                 "PENDIENTE": "Pendiente", "CUMPLIDO": "Cumplida"}


def leer_hora(texto):
    """Entiende «16:00», «16H00», «8h30» y «0800». Devuelve None si no puede."""
    limpio = str(texto or "").strip().upper().replace(" ", "").replace("H", ":").replace(".", ":")
    if limpio.isdigit() and len(limpio) in (3, 4):
        limpio = f"{limpio[:-2]}:{limpio[-2:]}"
    horas, _, minutos = limpio.partition(":")
    try:
        return time(int(horas), int(minutos or 0))
    except ValueError:
        return None


def nivel_oficio(oficio, ahora=None):
    """Devuelve el nivel de urgencia y los días que faltan (negativos si venció)."""
    ahora = ahora or datetime.now()
    dias = (date.fromisoformat(oficio["fecha_vencimiento"]) - ahora.date()).days
    hora = leer_hora(oficio["hora_vencimiento"])
    vencido = dias < 0 or (dias == 0 and hora is not None and ahora.time() > hora)

    if oficio["accion_vigente"] or oficio["estado"] in CERRADOS:
        nivel = "GESTIONADO"
    elif vencido:
        nivel = "VENCIDO"
    elif dias <= 3:
        nivel = "CRITICO"
    elif dias <= 7:
        nivel = "PROXIMO"
    else:
        nivel = "OK"
    return {"nivel": nivel, "etiqueta": NIVELES[nivel], "dias": dias}


def resumen(oficios, ahora=None):
    """Cuenta los oficios abiertos por nivel. Los cerrados van aparte."""
    cuenta = Counter()
    for o in oficios:
        if o["estado"] in CERRADOS:
            cuenta["CERRADO"] += 1
            continue
        nivel = nivel_oficio(o, ahora)["nivel"]
        cuenta[nivel] += 1
        cuenta["IMPORTANTE"] += o["importante"]
        if nivel in ("VENCIDO", "CRITICO") and not o["alerta_silenciada"]:
            cuenta["AVISO_" + nivel] += 1
    return cuenta


def periodo(tarea, dia=None):
    """Semana (2026-W23) o mes (2026-06) al que pertenece el cumplimiento."""
    dia = dia or date.today()
    if tarea["tipo"] == "SEMANAL":
        anio, semana, _ = dia.isocalendar()
        return f"{anio}-W{semana:02d}"
    return f"{dia:%Y-%m}"


def _vencimiento(tarea, dia):
    if tarea["tipo"] == "SEMANAL":
        if tarea["dia_semana"] not in DIAS:
            return None
        limite = dia + timedelta(days=DIAS.index(tarea["dia_semana"]) - dia.weekday())
    else:
        if not tarea["dia_mes"]:
            return None
        ultimo = calendar.monthrange(dia.year, dia.month)[1]  # el 31 en junio cae el 30
        limite = dia.replace(day=min(tarea["dia_mes"], ultimo))
    return datetime.combine(limite, leer_hora(tarea["hora_maxima"]) or time(23, 59))


def estado_tarea(tarea, cumplidas, ahora=None):
    ahora = ahora or datetime.now()
    limite = _vencimiento(tarea, ahora.date())
    if (tarea["id_procedimiento"], periodo(tarea, ahora.date())) in cumplidas:
        nivel = "CUMPLIDO"
    elif limite is None:
        nivel = "PENDIENTE"
    elif ahora > limite:
        nivel = "VENCIDO"
    elif limite.date() == ahora.date():
        nivel = "HOY"
    elif (limite.date() - ahora.date()).days <= 2:
        nivel = "PROXIMO"
    else:
        nivel = "PENDIENTE"
    return {"nivel": nivel, "etiqueta": NIVELES_TAREA[nivel]}
