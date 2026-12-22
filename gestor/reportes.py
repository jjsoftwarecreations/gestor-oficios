"""Reportes en Excel. Cada función recibe la base abierta y devuelve el archivo en memoria."""

from datetime import date
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .alertas import nivel_oficio

ACCIONES = {"DELEGO": "Delegado", "CUMPLIRA": "Lo cumple el responsable", "CANCELADO": "Cancelado",
            None: "Sin decisión"}


def _libro(titulo, columnas, filas):
    """Arma una hoja con encabezado fijo y filtros. «columnas» trae nombre y ancho."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = titulo
    for i, (nombre, ancho) in enumerate(columnas, start=1):
        celda = hoja.cell(1, i, nombre)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1F3A5F")
        celda.alignment = Alignment(vertical="center", wrap_text=True)
        hoja.column_dimensions[get_column_letter(i)].width = ancho
    hoja.row_dimensions[1].height = 24

    for n, fila in enumerate(filas, start=2):
        for i, valor in enumerate(fila, start=1):
            celda = hoja.cell(n, i, valor)
            celda.alignment = Alignment(vertical="top", wrap_text=True)
            if isinstance(valor, date):
                celda.number_format = "dd/mm/yyyy"
            elif isinstance(valor, str):
                celda.data_type = "s"  # un texto que empieza con «=» no debe volverse fórmula
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.dimensions

    memoria = BytesIO()
    libro.save(memoria)
    memoria.seek(0)
    return memoria


def _fecha(texto):
    return date.fromisoformat(texto[:10]) if texto else None


def oficios(bd):
    columnas = [("Código", 14), ("Número", 14), ("Asunto", 42), ("Remitente", 26), ("Destinatario", 26),
                ("Prioridad", 11), ("Importante", 12), ("Estado", 13), ("Fecha", 12), ("Vence", 12),
                ("Urgencia", 13), ("Decisión", 22)]
    return _libro("Oficios", columnas, (
        (o["codigo_oficio"], o["numero_oficio"], o["asunto"], o["remitente"], o["destinatario"],
         o["prioridad"].capitalize(), "Sí" if o["importante"] else "No", o["estado"].capitalize(),
         _fecha(o["fecha_creacion"]), _fecha(o["fecha_vencimiento"]), nivel_oficio(o)["etiqueta"],
         ACCIONES[o["accion_vigente"]])
        for o in bd.listar(incluir_archivados=True)))


def decisiones(bd):
    columnas = [("Código", 14), ("Asunto", 42), ("Decisión", 22), ("Delegado a", 24), ("Cargo", 22),
                ("Fecha", 12), ("Decidió", 22), ("Cumplimiento previsto", 14), ("Observaciones", 40),
                ("Prueba de cumplimiento", 30)]
    return _libro("Decisiones", columnas, (
        (d["codigo_oficio"], d["asunto"], ACCIONES[d["tipo_accion"]], d["delegado_a"], d["cargo_delegado"],
         _fecha(d["fecha_decision"]), d["quien_tomo_decision"], _fecha(d["fecha_cumplimiento_planificada"]),
         d["observaciones"], d["prueba_cumplimiento"])
        for d in bd.todas_las_decisiones()))


def disposiciones(bd):
    columnas = [("Código", 14), ("Tema", 42), ("Emisor", 26), ("Dirigido a", 26), ("Estado", 13),
                ("Fecha", 12), ("Vigente hasta", 14), ("Descripción", 48)]
    return _libro("Disposiciones", columnas, (
        (o["codigo_oficio"], o["asunto"], o["remitente"], o["destinatario"], o["estado"].capitalize(),
         _fecha(o["fecha_creacion"]), _fecha(o["fecha_vencimiento"]), o["descripcion"])
        for o in bd.listar(es_disposicion=True, incluir_archivados=True)))


TODOS = {"oficios": oficios, "decisiones": decisiones, "disposiciones": disposiciones}
