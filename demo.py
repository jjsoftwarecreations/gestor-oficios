"""Abre el programa con datos inventados, en una carpeta temporal.

Sirve para probarlo sin tocar datos propios: al cerrar, todo se borra.
"""

import io
import json
import tempfile
import textwrap
import threading
import webbrowser
from datetime import date, timedelta
from pathlib import Path

from werkzeug.datastructures import FileStorage

from gestor import archivos, crear_app, datos

PUERTO = 5000
RESPONSABLE = "Marta Solís"

# (días hasta el vencimiento, asunto, remitente, destinatario, prioridad, importante, disposición, hora, texto)
OFICIOS = [
    (-4, "Informe de avance del segundo trimestre", "Dirección Financiera", "Proyectos", "ALTA", 1, 0, "",
     "Se solicita el informe de avance del segundo trimestre con el detalle de actividades cumplidas, "
     "presupuesto usado y pendientes."),
    (2, "Renovación del contrato de internet", "Soporte Técnico", "Administración", "ALTA", 0, 0, "16:00",
     "El contrato actual termina este mes. Se adjuntan tres cotizaciones para que se elija proveedor."),
    (6, "Lista de participantes para la capacitación", "Talento Humano", "Proyectos", "MEDIA", 0, 0, "",
     "Cada área debe enviar los nombres de quienes asistirán a la capacitación de atención al público."),
    (15, "Inventario anual de equipos", "Administración", "Todas las áreas", "MEDIA", 0, 0, "",
     "Se pide revisar los equipos asignados a cada persona y reportar los que ya no funcionan."),
    (4, "Solicitud de uso del auditorio", "Colectivo Raíces", "Administración", "BAJA", 0, 0, "",
     "El colectivo pide el auditorio para una muestra de teatro comunitario con entrada libre."),
    (9, "Convenio de pasantías", "Instituto Los Ceibos", "Talento Humano", "MEDIA", 1, 0, "",
     "El instituto propone recibir a seis estudiantes durante tres meses, con horario de media jornada."),
    (12, "Mantenimiento del ascensor", "Elevadores Andinos", "Administración", "BAJA", 0, 0, "",
     "La empresa propone fecha para el mantenimiento semestral del ascensor."),
    (120, "Horario de atención en días festivos", "Dirección General", "Todas las áreas", "MEDIA", 0, 1, "",
     "En días festivos se atenderá de 08:00 a 13:00. Cada área organizará sus turnos."),
    (200, "Uso de vehículos en comisiones", "Dirección General", "Todas las áreas", "ALTA", 1, 1, "",
     "Toda salida debe registrarse antes, con el motivo, el conductor y el kilometraje inicial."),
    (-20, "Compra de sillas para la sala de lectura", "Biblioteca", "Administración", "MEDIA", 0, 0, "",
     "La biblioteca necesita doce sillas para la sala de lectura."),
]

DECISIONES = {
    5: {"tipo_accion": "DELEGO", "delegado_a": "Pablo Andrade", "cargo_delegado": "Coordinador de talento humano",
        "observaciones": "Revisar las condiciones del seguro antes de firmar."},
    6: {"tipo_accion": "DELEGO", "delegado_a": "Irene Cobo", "cargo_delegado": "Asistente administrativa"},
    4: {"tipo_accion": "CUMPLIRA", "observaciones": "Confirmar que el auditorio esté libre."},
    9: {"tipo_accion": "DELEGO", "delegado_a": "Irene Cobo", "cargo_delegado": "Asistente administrativa"},
}

TAREAS = [
    {"actividad": "Enviar el resumen de ventas", "tipo": "SEMANAL", "dia_semana": "LUNES", "hora_maxima": "10:00",
     "encargado": "Irene Cobo", "encargado_alterno": "Pablo Andrade"},
    {"actividad": "Revisar el buzón de sugerencias", "tipo": "SEMANAL", "dia_semana": "MIÉRCOLES",
     "hora_maxima": "15:00", "encargado": "Pablo Andrade"},
    {"actividad": "Publicar la cartelera de actividades", "tipo": "SEMANAL", "dia_semana": "VIERNES",
     "hora_maxima": "12:00", "encargado": "Irene Cobo"},
    {"actividad": "Pagar los servicios básicos", "tipo": "MENSUAL", "dia_mes": 5, "encargado": "Dirección Financiera"},
    {"actividad": "Entregar el rol de turnos", "tipo": "MENSUAL", "dia_mes": 28, "encargado": "Talento Humano"},
]


def pdf(titulo, remitente, destinatario, fecha, texto):
    """Escribe un PDF de una página. Evita instalar una librería solo para la demostración."""
    def seguro(linea):
        return linea.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")

    trazos = [f"BT /F2 17 Tf 70 760 Td ({seguro(remitente)}) Tj ET", "0.75 G 70 744 m 525 744 l S"]
    lineas = [fecha, "", "Para: " + destinatario, "Asunto: " + titulo, "", *textwrap.wrap(texto, 82), "",
              "Atentamente,", "", "", remitente, "", "Documento inventado para la demostración."]
    for i, linea in enumerate(lineas):
        trazos.append(f"BT /F1 11.5 Tf 70 {712 - i * 19} Td ({seguro(linea)}) Tj ET")
    contenido = "\n".join(trazos).encode("cp1252")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(contenido), contenido),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    salida, posiciones = b"%PDF-1.4\n", []
    for n, objeto in enumerate(objetos, start=1):
        posiciones.append(len(salida))
        salida += b"%d 0 obj\n%s\nendobj\n" % (n, objeto)
    tabla = b"".join(b"%010d 00000 n \n" % p for p in posiciones)
    return salida + b"xref\n0 7\n0000000000 65535 f \n%strailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        tabla, len(salida))


def cargar(carpeta):
    """Llena una carpeta nueva con los datos de ejemplo."""
    carpeta = Path(carpeta)
    (carpeta / "config.json").write_text(json.dumps({"usuario_responsable": RESPONSABLE}), encoding="utf-8")
    base = carpeta / "oficios.db"
    datos.preparar(base)
    hoy = date.today()
    with datos.abrir(base, RESPONSABLE) as bd:
        for i, fila in enumerate(OFICIOS):
            dias, asunto, remitente, destinatario, prioridad, importante, disposicion, hora, texto = fila
            emitido = hoy - timedelta(days=9 + i)
            oficio = bd.crear({
                "asunto": asunto, "remitente": remitente, "destinatario": destinatario, "prioridad": prioridad,
                "importante": importante, "es_disposicion": disposicion, "hora_vencimiento": hora, "descripcion": texto,
                "numero_oficio": f"{140 + i * 7}-{emitido.year}", "fecha_creacion": emitido.isoformat(),
                "fecha_vencimiento": (hoy + timedelta(days=dias)).isoformat()})
            documento = FileStorage(io.BytesIO(pdf(asunto, remitente, destinatario, f"{emitido:%d/%m/%Y}", texto)),
                                    filename="oficio.pdf")
            bd.guardar_principal(oficio["id_oficio"],
                                 archivos.guardar(documento, carpeta, oficio, "oficio_principal")["ruta"])
            if i in DECISIONES:
                bd.decidir(oficio, DECISIONES[i] | {
                    "fecha_cumplimiento_planificada": (hoy + timedelta(days=dias - 2)).isoformat()})
        cotizacion = FileStorage(io.BytesIO(b"Proveedor A: 45 al mes\nProveedor B: 52 al mes\nProveedor C: 39 al mes\n"),
                                 filename="Cotizaciones de internet.txt")
        contrato = bd.listar(texto="internet")[0]
        bd.agregar_anexo(contrato["id_oficio"], 1, archivos.guardar(cotizacion, carpeta, contrato, "anexo_1"))
        sillas = bd.listar(texto="sillas")[0]
        bd.cumplir(sillas, "Factura entregada a la Biblioteca")
        for tarea in TAREAS:
            bd.guardar_tarea(tarea)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="gestor_demo_", ignore_cleanup_errors=True) as temporal:
        cargar(temporal)
        direccion = f"http://127.0.0.1:{PUERTO}"
        print(f"Demostración lista en {direccion}. Para cerrarla, presiona Ctrl+C.")
        threading.Timer(1, webbrowser.open, [direccion]).start()
        crear_app(temporal).run(port=PUERTO)
