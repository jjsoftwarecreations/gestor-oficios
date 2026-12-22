"""Páginas de la aplicación."""

import shutil
from datetime import date, datetime
from urllib.parse import urlsplit

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    send_from_directory,
    url_for,
)

from . import alertas, archivos, datos, importar, reportes

bp = Blueprint("gestor", __name__)

TEMAS = {"claro": "Claro", "oscuro": "Oscuro"}
PRIORIDADES = ("ALTA", "MEDIA", "BAJA")
OBLIGATORIOS = {"remitente": "el remitente", "destinatario": "el destinatario", "asunto": "el asunto",
                "fecha_vencimiento": "la fecha de vencimiento"}
ANEXOS = ("anexo_1", "anexo_2", "anexo_3")


def abrir():
    return datos.abrir(current_app.config["BASE"], current_app.config["RESPONSABLE"])


def volver(por_defecto):
    """Regresa a la página anterior, solo si es de esta misma aplicación."""
    anterior = urlsplit(request.referrer or "")
    if anterior.netloc == request.host:
        return redirect(anterior.path + ("?" + anterior.query if anterior.query else ""))
    return redirect(por_defecto)


def buscar(bd, id_oficio):
    return bd.obtener(id_oficio) or abort(404)


def marcado(campo, origen=None):
    return (origen or request.form).get(campo) == "1"


@bp.before_app_request
def rechazar_otros_sitios():
    """La aplicación no pide clave: otra página abierta no debe poder enviarle datos."""
    if request.method == "POST":
        origen = request.headers.get("Origin")
        if origen and urlsplit(origen).netloc != request.host:
            abort(403)


@bp.after_app_request
def proteger(respuesta):
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    if respuesta.mimetype == "text/html":
        respuesta.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'self'"
    return respuesta


@bp.app_context_processor
def comunes():
    tema = request.cookies.get("tema")
    return {"responsable": current_app.config["RESPONSABLE"], "temas": TEMAS,
            "tema": tema if tema in TEMAS else "claro", "acciones": reportes.ACCIONES,
            "pares": lambda valores: [(v, v) for v in valores]}


@bp.app_template_filter("fecha")
def formato_fecha(valor):
    """2026-06-05 pasa a 05/06/2026, con la hora si la trae."""
    if not valor:
        return ""
    momento = datetime.fromisoformat(valor)
    return momento.strftime("%d/%m/%Y %H:%M" if " " in valor else "%d/%m/%Y")


# Oficios

@bp.get("/")
def panel():
    filtros = {c: request.args.get(c, "").strip()
               for c in ("texto", "estado", "prioridad", "remitente", "tipo_accion", "desde", "hasta")}
    filtros |= {c: marcado(c, request.args) for c in ("importante", "es_disposicion", "incluir_archivados")}
    nivel = request.args.get("nivel", "")
    with abrir() as bd:
        lista = [(o, alertas.nivel_oficio(o)) for o in bd.listar(**filtros)]
        tareas = bd.tareas()
        cumplidas = bd.cumplidas(_periodos())
        return render_template(
            "panel.html", oficios=[x for x in lista if not nivel or x[1]["nivel"] == nivel],
            resumen=alertas.resumen(bd.listar(incluir_archivados=True)), filtros=filtros, nivel=nivel,
            remitentes=bd.remitentes(),
            tareas_urgentes=sum(alertas.estado_tarea(t, cumplidas)["nivel"] in ("VENCIDO", "HOY") for t in tareas))


def leer_formulario():
    """Limpia lo escrito y devuelve también la lista de problemas."""
    d = {c: request.form.get(c, "").strip() for c in datos.EDITABLES + ("notas_iniciales",)}
    problemas = [f"Falta {nombre}." for campo, nombre in OBLIGATORIOS.items() if not d[campo]]
    for campo in ("fecha_creacion", "fecha_vencimiento"):
        try:
            if d[campo]:
                date.fromisoformat(d[campo])
        except ValueError:
            problemas.append(f"La fecha «{d[campo]}» no es válida.")
    if d["hora_vencimiento"] and not alertas.leer_hora(d["hora_vencimiento"]):
        problemas.append(f"La hora «{d['hora_vencimiento']}» no es válida.")
    if d["prioridad"] not in PRIORIDADES:
        d["prioridad"] = "MEDIA"
    d |= {c: marcado(c) for c in ("importante", "es_disposicion")}
    return d, problemas


def subidos(*campos):
    """Archivos que llegaron de verdad, ya con el tipo revisado."""
    llegaron = [request.files[c] for c in campos if request.files.get(c) and request.files[c].filename]
    for archivo in llegaron:
        archivos.extension(archivo)
    return llegaron


@bp.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    if request.method == "GET":
        return render_template("oficio_form.html", oficio={"fecha_creacion": datos.hoy(), "prioridad": "MEDIA"})

    d, problemas = leer_formulario()
    base, carpeta = current_app.config["CARPETA"], None
    try:
        principal, anexos = subidos("pdf_principal"), subidos(*ANEXOS)
        if not principal:
            problemas.append("Falta el documento principal.")
        if problemas:
            raise ValueError(" ".join(problemas))
        with abrir() as bd:
            oficio = bd.crear(d)
            carpeta = base / archivos.carpeta_de(oficio)
            guardado = archivos.guardar(principal[0], base, oficio, "oficio_principal")
            bd.guardar_principal(oficio["id_oficio"], guardado["ruta"])
            for n, anexo in enumerate(anexos, start=1):
                bd.agregar_anexo(oficio["id_oficio"], n, archivos.guardar(anexo, base, oficio, f"anexo_{n}"))
    except ValueError as error:
        if carpeta:  # el oficio no se guardó: sus archivos tampoco deben quedar
            shutil.rmtree(carpeta, ignore_errors=True)
        flash(f"No se guardó el oficio. {str(error)[0].upper()}{str(error)[1:]}", "error")
        return render_template("oficio_form.html", oficio=d), 400
    flash(f"Oficio {oficio['codigo_oficio']} registrado.")
    return redirect(url_for(".detalle", id_oficio=oficio["id_oficio"]))


@bp.get("/oficio/<int:id_oficio>")
def detalle(id_oficio):
    with abrir() as bd:
        oficio = buscar(bd, id_oficio)
        decisiones = bd.decisiones(id_oficio)
        return render_template("detalle.html", oficio=oficio, nivel=alertas.nivel_oficio(oficio),
                               anexos=bd.anexos(id_oficio), vigente=decisiones[0] if decisiones else None,
                               historial=bd.historial(id_oficio))


@bp.route("/oficio/<int:id_oficio>/editar", methods=["GET", "POST"])
def editar(id_oficio):
    base = current_app.config["CARPETA"]
    with abrir() as bd:
        oficio = buscar(bd, id_oficio)
        if request.method == "GET":
            return render_template("oficio_form.html", oficio=oficio, anexos=bd.anexos(id_oficio))
        d, problemas = leer_formulario()
        try:
            principal, anexos = subidos("pdf_principal"), subidos(*ANEXOS)
            if problemas:
                raise ValueError(" ".join(problemas))
            bd.editar(oficio, d, request.form.get("razon", "").strip())
            for marca in ("importante", "es_disposicion"):
                if bool(oficio[marca]) != d[marca]:
                    bd.marcar(oficio, marca, d[marca])
            if principal:
                guardado = archivos.guardar(principal[0], base, oficio, "oficio_principal")
                bd.guardar_principal(id_oficio, guardado["ruta"])
                bd.anotar(id_oficio, "EDICION", f"Documento principal reemplazado por {guardado['nombre']}")
                if oficio["ruta_pdf"] and oficio["ruta_pdf"] != guardado["ruta"]:
                    (base / oficio["ruta_pdf"]).unlink(missing_ok=True)
            for anexo in anexos:
                n = bd.siguiente_anexo(id_oficio)
                bd.agregar_anexo(id_oficio, n, archivos.guardar(anexo, base, oficio, f"anexo_{n}"))
                bd.anotar(id_oficio, "EDICION", f"Anexo agregado: {anexo.filename}")
        except ValueError as error:
            bd.conn.rollback()
            flash(f"No se guardaron los cambios. {str(error)[0].upper()}{str(error)[1:]}", "error")
            return render_template("oficio_form.html", oficio=dict(oficio) | d, anexos=bd.anexos(id_oficio)), 400
    flash("Cambios guardados.")
    return redirect(url_for(".detalle", id_oficio=id_oficio))


@bp.route("/oficio/<int:id_oficio>/decidir", methods=["GET", "POST"])
def decidir(id_oficio):
    with abrir() as bd:
        oficio = buscar(bd, id_oficio)
        decisiones = bd.decisiones(id_oficio)
        d = {c: request.form.get(c, "").strip() or None for c in
             ("tipo_accion", "delegado_a", "cargo_delegado", "fecha_delegacion",
              "fecha_cumplimiento_planificada", "observaciones")}
        if request.method == "POST":
            if d["tipo_accion"] == "DELEGO" and not d["delegado_a"]:
                flash("Escribe a quién se lo delegas.", "error")
            elif d["tipo_accion"] in ("DELEGO", "CUMPLIRA", "CANCELADO"):
                if d["tipo_accion"] != "DELEGO":
                    d |= dict.fromkeys(("delegado_a", "cargo_delegado", "fecha_delegacion"))
                bd.decidir(oficio, d)
                flash("Decisión guardada.")
                return redirect(url_for(".detalle", id_oficio=id_oficio))
            else:
                flash("Elige una de las tres opciones.", "error")
        return render_template("decidir.html", oficio=oficio, vigente=decisiones[0] if decisiones else None, d=d)


@bp.post("/oficio/<int:id_oficio>/<accion>")
def accion(id_oficio, accion):
    """Acciones de un solo clic sobre un oficio."""
    with abrir() as bd:
        oficio = buscar(bd, id_oficio)
        match accion:
            case "importante" | "es_disposicion":
                bd.marcar(oficio, accion, not oficio[accion])
                return volver(url_for(".detalle", id_oficio=id_oficio))
            case "silenciar":
                bd.silenciar(oficio, not oficio["alerta_silenciada"])
                flash("Alerta reactivada." if oficio["alerta_silenciada"] else "Alerta silenciada.")
            case "cumplir":
                bd.cumplir(oficio, request.form.get("prueba", "").strip() or "Cumplido")
                flash("Oficio cumplido y archivado.")
            case "archivar":
                bd.archivar(oficio)
                flash("Oficio archivado.")
            case "restaurar":
                bd.restaurar(oficio)
                flash("Oficio restaurado.")
            case _:
                abort(404)
    return redirect(url_for(".detalle", id_oficio=id_oficio))


@bp.get("/oficio/<int:id_oficio>/documento", defaults={"id_anexo": None})
@bp.get("/oficio/<int:id_oficio>/anexo/<int:id_anexo>")
def documento(id_oficio, id_anexo):
    with abrir() as bd:
        if id_anexo is None:
            ruta, nombre = buscar(bd, id_oficio)["ruta_pdf"], None
        else:
            anexo = next((a for a in bd.anexos(id_oficio) if a["id_anexo"] == id_anexo), None) or abort(404)
            ruta, nombre = anexo["ruta_archivo"], anexo["nombre_archivo"]
    return send_from_directory(current_app.config["CARPETA"], ruta or abort(404),
                               as_attachment=marcado("descargar", request.args), download_name=nombre)


@bp.post("/oficio/<int:id_oficio>/anexo/<int:id_anexo>/eliminar")
def eliminar_anexo(id_oficio, id_anexo):
    with abrir() as bd:
        anexo = next((a for a in bd.anexos(id_oficio) if a["id_anexo"] == id_anexo), None) or abort(404)
        bd.quitar_anexo(anexo)
    (current_app.config["CARPETA"] / anexo["ruta_archivo"]).unlink(missing_ok=True)
    flash("Anexo eliminado.")
    return volver(url_for(".detalle", id_oficio=id_oficio))


# Consultas

@bp.get("/decisiones")
def decisiones():
    filtros = {c: request.args.get(c, "").strip() for c in ("texto", "tipo_accion", "delegado_a", "desde", "hasta")}
    filtros["incluir_archivados"] = marcado("incluir_archivados", request.args)
    with abrir() as bd:
        return render_template("decisiones.html", decisiones=bd.decisiones_vigentes(**filtros), filtros=filtros,
                               personas=[p["delegado_a"] for p in bd.delegados()])


@bp.get("/disposiciones")
def disposiciones():
    filtros = {c: request.args.get(c, "").strip() for c in ("texto", "remitente")}
    filtros["incluir_archivados"] = marcado("incluir_archivados", request.args)
    with abrir() as bd:
        return render_template("disposiciones.html", oficios=bd.listar(es_disposicion=True, **filtros),
                               filtros=filtros, emisores=bd.remitentes(solo_disposiciones=True))


@bp.get("/personas")
def personas():
    with abrir() as bd:
        return render_template("personas.html", delegados=bd.delegados(), destinatarios=bd.destinatarios())


# Tareas que se repiten

def _periodos():
    return [alertas.periodo({"tipo": t}) for t in ("SEMANAL", "MENSUAL")]


@bp.get("/tareas")
def tareas():
    with abrir() as bd:
        cumplidas = bd.cumplidas(_periodos())
        lista = [(t, alertas.estado_tarea(t, cumplidas)) for t in bd.tareas()]
    cuenta = {n: sum(e["nivel"] == n for _, e in lista) for n in alertas.NIVELES_TAREA}
    return render_template("tareas.html", cuenta=cuenta,
                           semanales=[x for x in lista if x[0]["tipo"] == "SEMANAL"],
                           mensuales=[x for x in lista if x[0]["tipo"] == "MENSUAL"])


@bp.route("/tareas/nueva", methods=["GET", "POST"], defaults={"id_tarea": None})
@bp.route("/tareas/<int:id_tarea>", methods=["GET", "POST"])
def tarea(id_tarea):
    with abrir() as bd:
        guardada = (bd.tarea(id_tarea) or abort(404)) if id_tarea else {"tipo": "SEMANAL"}
        if request.method == "GET":
            return render_template("tarea_form.html", tarea=guardada, id_tarea=id_tarea, dias=datos.DIAS)
        d = {c: request.form.get(c, "").strip() for c in datos.CAMPOS_TAREA}
        hora = alertas.leer_hora(d["hora_maxima"])
        semanal = d["tipo"] == "SEMANAL"
        dia_correcto = (d["dia_semana"] in datos.DIAS if semanal
                        else d["dia_mes"].isdigit() and 1 <= int(d["dia_mes"]) <= 31)
        if not d["actividad"] or d["tipo"] not in ("SEMANAL", "MENSUAL") or not dia_correcto:
            flash("Escribe la actividad y elige el día en que se cumple.", "error")
        elif d["hora_maxima"] and not hora:
            flash(f"La hora «{d['hora_maxima']}» no es válida.", "error")
        else:
            d.update(hora_maxima=f"{hora:%H:%M}" if hora else None,
                     dia_semana=d["dia_semana"] if semanal else None,
                     dia_mes=None if semanal else int(d["dia_mes"]))
            bd.guardar_tarea(d, id_tarea)
            flash("Tarea guardada.")
            return redirect(url_for(".tareas"))
        return render_template("tarea_form.html", tarea=d, id_tarea=id_tarea, dias=datos.DIAS), 400


@bp.post("/tareas/<int:id_tarea>/<accion>")
def accion_tarea(id_tarea, accion):
    with abrir() as bd:
        guardada = bd.tarea(id_tarea) or abort(404)
        match accion:
            case "cumplir":
                bd.cumplir_tarea(id_tarea, alertas.periodo(guardada))
            case "deshacer":
                bd.deshacer_tarea(id_tarea, alertas.periodo(guardada))
            case "desactivar":
                bd.desactivar_tarea(id_tarea)
                flash("Tarea desactivada.")
            case _:
                abort(404)
    return redirect(url_for(".tareas"))


@bp.post("/tareas/importar")
def importar_tareas():
    archivo = request.files.get("excel")
    if not archivo or not archivo.filename:
        flash("Elige un archivo de Excel.", "error")
        return redirect(url_for(".tareas"))
    try:
        with abrir() as bd:
            creadas, repetidas = importar.importar(archivo.read(), bd)
        flash(f"Tareas nuevas: {creadas}. Ya existían: {repetidas}.")
    except ValueError as error:
        flash(f"No se importó nada: {error}.", "error")
    return redirect(url_for(".tareas"))


# Reportes y apariencia

@bp.get("/reportes", defaults={"tipo": None})
@bp.get("/reportes/<tipo>.xlsx")
def reporte(tipo):
    if tipo is None:
        return render_template("reportes.html")
    crear = reportes.TODOS.get(tipo) or abort(404)
    with abrir() as bd:
        archivo = crear(bd)
    return send_file(archivo, as_attachment=True, download_name=f"{tipo}_{datos.hoy()}.xlsx")


@bp.post("/tema")
def tema():
    respuesta = volver(url_for(".panel"))
    if request.form.get("tema") in TEMAS:
        respuesta.set_cookie("tema", request.form["tema"], max_age=365 * 24 * 3600, samesite="Lax")
    return respuesta
