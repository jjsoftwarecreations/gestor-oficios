"""Pruebas de punta a punta. Cada una usa su propia carpeta temporal."""

import re
from datetime import datetime, timedelta
from io import BytesIO

import pytest
from openpyxl import Workbook, load_workbook

import demo
from gestor import alertas, archivos, crear_app, datos

PDF = b"%PDF-1.4\n%%EOF"


@pytest.fixture
def app(tmp_path):
    return crear_app(tmp_path)


@pytest.fixture
def web(app):
    return app.test_client()


@pytest.fixture
def bd(app):
    with datos.abrir(app.config["BASE"], "Marta") as abierta:
        yield abierta


def dentro_de(dias):
    return (datetime.now() + timedelta(days=dias)).strftime("%Y-%m-%d")


def enviar(web, ruta="/nuevo", **cambios):
    formulario = {"asunto": "Informe mensual", "remitente": "Finanzas", "destinatario": "Proyectos",
                  "prioridad": "MEDIA", "fecha_creacion": dentro_de(0), "fecha_vencimiento": dentro_de(30),
                  "pdf_principal": (BytesIO(PDF), "oficio.pdf")} | cambios
    return web.post(ruta, data={k: v for k, v in formulario.items() if v is not None},
                    content_type="multipart/form-data")


def crear(web, **cambios):
    respuesta = enviar(web, **cambios)
    assert respuesta.status_code == 302, respuesta.text
    return int(respuesta.location.rsplit("/", 1)[1])


# Registro

def test_registra_un_oficio_con_sus_archivos(web, app):
    n = crear(web, anexo_1=(BytesIO(b"hola"), "Año 1.txt"), anexo_3=(BytesIO(b"chao"), "b.txt"))
    pagina = web.get(f"/oficio/{n}").text
    assert "Informe mensual" in pagina and "Año 1.txt" in pagina and "b.txt" in pagina
    assert web.get(f"/oficio/{n}/documento").data == PDF
    assert web.get(f"/oficio/{n}/anexo/2").data == b"chao"


@pytest.mark.parametrize("cambios, mensaje", [
    ({"asunto": "  "}, "Falta el asunto"),
    ({"fecha_vencimiento": "2026-02-31"}, "no es válida"),
    ({"hora_vencimiento": "99:99"}, "no es válida"),
    ({"pdf_principal": None}, "Falta el documento principal"),
    ({"pdf_principal": (BytesIO(b"x"), "virus.exe")}, "no se admite"),
    ({"anexo_2": (BytesIO(b"x"), "pagina.html")}, "no se admite"),
])
def test_rechaza_datos_incorrectos_sin_dejar_restos(web, app, cambios, mensaje):
    respuesta = enviar(web, **cambios)
    assert respuesta.status_code == 400 and mensaje in respuesta.text.replace("No se admite", "no se admite")
    assert "Todavía no hay oficios" in web.get("/").text
    assert not list((app.config["CARPETA"] / "Datos").rglob("*.*"))


def test_un_archivo_demasiado_grande_no_deja_restos(web, app, monkeypatch):
    monkeypatch.setattr(archivos, "MAXIMO", 5)
    assert "pesa más de" in enviar(web).text
    assert "Todavía no hay oficios" in web.get("/").text
    assert not list((app.config["CARPETA"] / "Datos").rglob("*.*"))


def test_el_codigo_sigue_despues_del_999(bd):
    d = {"asunto": "a", "remitente": "b", "destinatario": "c", "fecha_vencimiento": dentro_de(1)}
    anio = datetime.now().year
    primero = bd.crear(d)
    assert primero["codigo_oficio"] == f"OF-{anio}-001"
    bd.conn.execute("UPDATE oficios SET codigo_oficio = ?", (f"OF-{anio}-999",))
    assert [bd.crear(d)["codigo_oficio"] for _ in range(2)] == [f"OF-{anio}-1000", f"OF-{anio}-1001"]


# Edición e historial

def test_editar_anota_solo_lo_que_cambio(web, bd):
    n = crear(web)
    enviar(web, f"/oficio/{n}/editar", asunto="Informe anual", razon="Error de tipeo", pdf_principal=None)
    ediciones = [h for h in bd.historial(n) if h["tipo_cambio"] == "EDICION"]
    assert [(e["valor_anterior"], e["valor_nuevo"], e["razon"]) for e in ediciones] == [
        ("Informe mensual", "Informe anual", "Error de tipeo")]


def test_una_edicion_rechazada_no_guarda_nada(web, bd):
    n = crear(web)
    respuesta = enviar(web, f"/oficio/{n}/editar", asunto="Otro", pdf_principal=(BytesIO(b"x"), "a.exe"))
    assert respuesta.status_code == 400 and 'value="Otro"' in respuesta.text
    assert bd.obtener(n)["asunto"] == "Informe mensual"


def test_un_reemplazo_demasiado_grande_conserva_el_documento(web, monkeypatch):
    n = crear(web)
    monkeypatch.setattr(archivos, "MAXIMO", 20)
    respuesta = enviar(web, f"/oficio/{n}/editar", pdf_principal=(BytesIO(b"x" * 50), "nuevo.pdf"))
    assert respuesta.status_code == 400 and web.get(f"/oficio/{n}/documento").data == PDF


def test_agregar_y_eliminar_un_anexo(web, app, bd):
    n = crear(web)
    enviar(web, f"/oficio/{n}/editar", pdf_principal=None, anexo_1=(BytesIO(b"nota"), "nota.txt"))
    anexo = bd.anexos(n)[0]
    ruta = app.config["CARPETA"] / anexo["ruta_archivo"]
    assert ruta.read_bytes() == b"nota"
    web.post(f"/oficio/{n}/anexo/{anexo['id_anexo']}/eliminar")
    assert not ruta.exists() and not bd.anexos(n)


# Decisiones

def test_cambiar_de_decision_conserva_la_anterior(web, bd):
    n = crear(web)
    web.post(f"/oficio/{n}/decidir", data={"tipo_accion": "DELEGO", "delegado_a": "Irene", "cargo_delegado": "Asistente"})
    web.post(f"/oficio/{n}/decidir", data={"tipo_accion": "CUMPLIRA", "fecha_cumplimiento_planificada": dentro_de(5)})
    vigente, anterior = bd.decisiones(n)
    assert (vigente["tipo_accion"], vigente["fecha_cumplimiento_planificada"]) == ("CUMPLIRA", dentro_de(5))
    assert (anterior["tipo_accion"], anterior["delegado_a"]) == ("DELEGO", "Irene")
    assert bd.obtener(n)["accion_vigente"] == "CUMPLIRA"


def test_delegar_exige_una_persona(web, bd):
    n = crear(web)
    assert "Escribe a quién" in web.post(f"/oficio/{n}/decidir", data={"tipo_accion": "DELEGO"}).text
    assert not bd.decisiones(n)


def test_cumplir_archiva_y_se_puede_restaurar(web, bd):
    n = crear(web)
    web.post(f"/oficio/{n}/decidir", data={"tipo_accion": "DELEGO", "delegado_a": "Irene"})
    web.post(f"/oficio/{n}/cumplir", data={"prueba": "Enviado por correo"})
    assert bd.obtener(n)["estado"] == "ARCHIVADO" and bd.decisiones(n)[0]["prueba_cumplimiento"] == "Enviado por correo"
    assert "Informe mensual" not in web.get("/").text
    assert "Informe mensual" in web.get("/?estado=CERRADO").text
    web.post(f"/oficio/{n}/restaurar")
    assert bd.obtener(n)["estado"] == "PROCESADO" and "Informe mensual" in web.get("/").text


def test_personas_muestra_el_trabajo_pendiente(web, bd):
    for _ in range(2):
        web.post(f"/oficio/{crear(web)}/decidir", data={"tipo_accion": "DELEGO", "delegado_a": "Irene"})
    assert tuple(bd.delegados()[0]) == ("Irene", None, 2, 2)
    assert "Irene" in web.get("/personas").text


# Búsqueda y alertas

def test_filtros_del_panel(web):
    crear(web, asunto="Compra de sillas", importante="1", fecha_vencimiento=dentro_de(-2))
    crear(web, asunto="Uso del 100% del presupuesto", es_disposicion="1")
    for consulta, esperado in {"nivel=VENCIDO": "sillas", "importante=1": "sillas", "texto=100%25": "presupuesto",
                               "es_disposicion=1": "presupuesto", f"hasta={dentro_de(0)}": "sillas"}.items():
        pagina = web.get("/?" + consulta).text
        encontrados = {p for p in ("sillas", "presupuesto") if re.search(rf'class="asunto"[^>]*>[^<]*{p}', pagina)}
        assert encontrados == {esperado}, consulta
    assert "Ningún oficio coincide" in web.get("/?texto=_____nada").text


def test_busca_sin_importar_acentos_ni_mayusculas(web):
    numero = crear(web, asunto="Renovación del Área", remitente="José Núñez")
    crear(web, asunto="Otro tema")
    web.post(f"/oficio/{numero}/decidir", data={"tipo_accion": "DELEGO", "delegado_a": "Inés"})
    for texto in ("renovacion", "ÁREA", "area", "jose nunez", "JOSÉ"):
        pagina = web.get("/", query_string={"texto": texto}).text
        assert "Renovación del Área" in pagina and "Otro tema" not in pagina, texto
    assert "Renovación" in web.get("/decisiones?texto=ines").text
    # Cada columna se compara por separado: el final de una y el inicio de otra no hacen coincidencia.
    assert "Ningún oficio coincide" in web.get("/?texto=area+jose").text


@pytest.mark.parametrize("dias, hora, nivel", [
    (-1, None, "VENCIDO"), (0, None, "CRITICO"), (0, "11:59", "VENCIDO"), (0, "12:01", "CRITICO"),
    (3, None, "CRITICO"), (4, None, "PROXIMO"), (7, None, "PROXIMO"), (8, None, "OK")])
def test_urgencia_segun_la_fecha(dias, hora, nivel):
    ahora = datetime(2026, 6, 10, 12, 0)
    oficio = {"fecha_vencimiento": f"{ahora + timedelta(days=dias):%Y-%m-%d}", "hora_vencimiento": hora,
              "accion_vigente": None, "estado": "PENDIENTE"}
    assert alertas.nivel_oficio(oficio, ahora)["nivel"] == nivel
    assert alertas.nivel_oficio(oficio | {"accion_vigente": "DELEGO"}, ahora)["nivel"] == "GESTIONADO"


def test_silenciar_quita_el_aviso_pero_no_la_urgencia(web):
    n = crear(web, fecha_vencimiento=dentro_de(-1))
    assert "sin decidir y ya vencido" in web.get("/").text
    web.post(f"/oficio/{n}/silenciar")
    pagina = web.get("/").text
    assert "sin decidir y ya vencido" not in pagina and "sello vencido" in pagina
    web.post(f"/oficio/{n}/silenciar")
    assert "sin decidir y ya vencido" in web.get("/").text


@pytest.mark.parametrize("texto, esperado", [
    ("16:00", "16:00"), ("16H00", "16:00"), ("8h30", "08:30"), ("0800", "08:00"), ("800", "08:00"),
    ("9", "09:00"), ("25:00", None), ("tarde", None), ("", None), (None, None)])
def test_formas_de_escribir_la_hora(texto, esperado):
    hora = alertas.leer_hora(texto)
    assert (f"{hora:%H:%M}" if hora else None) == esperado


# Tareas que se repiten

@pytest.mark.parametrize("cambios, momento, nivel", [
    ({"dia_semana": "LUNES", "hora_maxima": "10:00"}, "2026-06-08 09:59", "HOY"),
    ({"dia_semana": "LUNES", "hora_maxima": "10:00"}, "2026-06-08 10:01", "VENCIDO"),
    ({"dia_semana": "VIERNES"}, "2026-06-10 08:00", "PROXIMO"),
    ({"dia_semana": "VIERNES"}, "2026-06-09 08:00", "PENDIENTE"),
    ({"tipo": "MENSUAL", "dia_mes": 31}, "2026-06-30 08:00", "HOY"),
    ({"tipo": "MENSUAL", "dia_mes": 5}, "2026-06-06 08:00", "VENCIDO")])
def test_estado_de_una_tarea(cambios, momento, nivel):
    tarea = {"id_procedimiento": 1, "tipo": "SEMANAL", "dia_semana": None, "dia_mes": None, "hora_maxima": None} | cambios
    momento = datetime.fromisoformat(momento)
    assert alertas.estado_tarea(tarea, set(), momento)["nivel"] == nivel
    hecha = {(1, alertas.periodo(tarea, momento.date()))}
    assert alertas.estado_tarea(tarea, hecha, momento)["nivel"] == "CUMPLIDO"


def test_crear_cumplir_y_desactivar_una_tarea(web, bd):
    web.post("/tareas/nueva", data={"actividad": "Enviar resumen", "tipo": "SEMANAL", "dia_semana": "LUNES",
                                    "hora_maxima": "8h30"})
    tarea = bd.tareas()[0]
    assert tarea["hora_maxima"] == "08:30"
    for _ in range(2):  # repetir el clic no debe fallar
        web.post(f"/tareas/{tarea['id_procedimiento']}/cumplir")
    assert len(bd.cumplidas([alertas.periodo(tarea)])) == 1
    web.post(f"/tareas/{tarea['id_procedimiento']}/deshacer")
    assert not bd.cumplidas([alertas.periodo(tarea)])
    web.post(f"/tareas/{tarea['id_procedimiento']}/desactivar")
    assert not bd.tareas()


def test_tarea_mensual_exige_un_dia_valido(web, bd):
    assert web.post("/tareas/nueva", data={"actividad": "Pagar", "tipo": "MENSUAL", "dia_mes": "32"}).status_code == 400
    assert not bd.tareas()


def excel(**hojas):
    libro = Workbook()
    libro.remove(libro.active)
    for nombre, filas in hojas.items():
        hoja = libro.create_sheet(nombre)
        for fila in filas:
            hoja.append(fila)
    memoria = BytesIO()
    libro.save(memoria)
    return BytesIO(memoria.getvalue()), "tareas.xlsx"


def importar(web, archivo):
    return web.post("/tareas/importar", data={"excel": archivo}, follow_redirects=True).text


def test_importar_tareas_desde_excel(web, bd):
    hojas = {"SEMANALES": [["Actividad", "DÍA", "Hora"], ["Resumen", "Miercoles", "12H00"], ["Boletín", None, None]],
             "MENSUALES": [["Día", "Actividad"], [5, "Pagar servicios"], [28, "Pagar servicios"]]}
    assert "Tareas nuevas: 4. Ya existían: 0." in importar(web, excel(**hojas))
    assert "Tareas nuevas: 0. Ya existían: 4." in importar(web, excel(**hojas))
    assert [(t["actividad"], t["dia_semana"], t["dia_mes"], t["hora_maxima"]) for t in bd.tareas()] == [
        ("Boletín", "MIÉRCOLES", None, None), ("Resumen", "MIÉRCOLES", None, "12:00"),
        ("Pagar servicios", None, 5, None), ("Pagar servicios", None, 28, None)]


@pytest.mark.parametrize("archivo, mensaje", [
    (lambda: (BytesIO(b"no es excel"), "a.xlsx"), "no es un Excel válido"),
    (lambda: excel(Hoja1=[["Día", "Actividad"]]), "SEMANALES o MENSUALES"),
    (lambda: excel(SEMANALES=[["Actividad"], ["x"]]), "le faltan las columnas"),
    (lambda: excel(SEMANALES=[["Día", "Actividad"], ["Lunes", "a"], ["Feriado", "b"]]), "«Feriado» en la fila 3")])
def test_un_excel_con_errores_no_importa_nada(web, bd, archivo, mensaje):
    assert mensaje in importar(web, archivo())
    assert not bd.tareas()


# Reportes, respaldo y seguridad

def test_reportes_de_excel(web):
    n = crear(web, asunto="=1+1", es_disposicion="1")
    web.post(f"/oficio/{n}/decidir", data={"tipo_accion": "CUMPLIRA"})
    for tipo in ("oficios", "decisiones", "disposiciones"):
        hoja = load_workbook(BytesIO(web.get(f"/reportes/{tipo}.xlsx").data)).active
        texto = next(c for c in hoja[2] if c.value == "=1+1")
        assert texto.data_type == "s", "un asunto no debe convertirse en fórmula"
        assert any(isinstance(c.value, datetime) for c in hoja[2]), "las fechas deben ser fechas de Excel"
    assert web.get("/reportes/otro.xlsx").status_code == 404


def test_respaldo_diario_conserva_los_ultimos(app, web):
    crear(web)
    carpeta = app.config["CARPETA"] / "Datos" / "Backups"
    carpeta.mkdir(parents=True)
    for dia in range(1, 25):
        (carpeta / f"auto_2020-01-{dia:02d}.db").touch()
    copia = archivos.respaldar(app.config["BASE"])
    assert len(list(carpeta.glob("*.db"))) == 20 and copia.exists()
    with datos.abrir(copia) as bd:
        assert len(bd.listar()) == 1


def test_rechaza_envios_desde_otras_paginas(web, bd):
    n = crear(web)
    assert web.post(f"/oficio/{n}/archivar", headers={"Origin": "https://otro.example"}).status_code == 403
    assert web.get("/", headers={"Host": "otro.example"}).status_code == 400
    assert bd.obtener(n)["estado"] == "PENDIENTE"
    respuesta = web.post("/tema", data={"tema": "oscuro"}, headers={"Referer": "https://otro.example/x"})
    assert respuesta.location == "/"


def test_lo_escrito_se_muestra_como_texto(web):
    n = crear(web, asunto="<script>alert(1)</script>")
    assert "<script>alert" not in web.get("/").text + web.get(f"/oficio/{n}").text


def test_la_demostracion_abre_en_todas_las_paginas(tmp_path):
    demo.cargar(tmp_path)
    web = crear_app(tmp_path).test_client()
    for ruta in ("/", "/nuevo", "/oficio/1", "/oficio/1/editar", "/oficio/6/decidir", "/oficio/1/documento",
                 "/decisiones", "/disposiciones", "/personas", "/tareas", "/tareas/1", "/reportes"):
        assert web.get(ruta).status_code == 200, ruta
    assert web.get("/oficio/999").status_code == 404
