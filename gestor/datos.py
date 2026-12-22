"""Acceso a la base de datos.

Cada operación que cambia un oficio deja constancia en el historial dentro de
la misma transacción: o se guardan las dos cosas, o ninguna.
"""

import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

ESQUEMA = Path(__file__).with_name("esquema.sql")
DIAS = ("LUNES", "MARTES", "MIÉRCOLES", "JUEVES", "VIERNES", "SÁBADO", "DOMINGO")
CERRADOS = ("ARCHIVADO", "CANCELADO")

EDITABLES = ("numero_oficio", "remitente", "destinatario", "asunto", "descripcion", "prioridad",
             "fecha_creacion", "fecha_vencimiento", "hora_vencimiento")
CAMPOS_TAREA = ("actividad", "tipo", "dia_semana", "dia_mes", "hora_maxima", "plazo_revision",
                "encargado", "encargado_alterno", "referencia", "medio")

# Un oficio junto a su decisión vigente, que es la última registrada.
OFICIO = """
    SELECT o.*, d.tipo_accion AS accion_vigente, d.delegado_a AS accion_delegado_a
    FROM oficios o
    LEFT JOIN disposiciones d ON d.id_disposicion =
        (SELECT MAX(id_disposicion) FROM disposiciones WHERE id_oficio = o.id_oficio)
"""


def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def hoy():
    return datetime.now().strftime("%Y-%m-%d")


def preparar(ruta):
    """Crea la base si no existe."""
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    with abrir(ruta) as bd:
        bd.conn.executescript(ESQUEMA.read_text(encoding="utf-8"))


def simple(valor):
    """Minúsculas y sin acentos, para comparar textos escritos de distinta forma."""
    texto = unicodedata.normalize("NFD", str(valor or "").strip().lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _buscar_en(*columnas):
    """Condición que busca un texto en varias columnas. El salto evita que coincida entre dos."""
    return "instr(simple(" + " || char(10) || ".join(f"coalesce({c}, '')" for c in columnas) + "), ?)"


@contextmanager
def abrir(ruta, responsable="Responsable"):
    """Abre la base, guarda al terminar bien y deshace todo si algo falla."""
    conn = sqlite3.connect(ruta)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.create_function("simple", 1, simple, deterministic=True)
    try:
        with conn:
            yield Datos(conn, responsable)
    finally:
        conn.close()


class Datos:
    """Operaciones disponibles sobre una conexión abierta."""

    def __init__(self, conn, responsable):
        self.conn = conn
        self.responsable = responsable

    def _todos(self, sql, valores=()):
        return self.conn.execute(sql, valores).fetchall()

    def _uno(self, sql, valores=()):
        return self.conn.execute(sql, valores).fetchone()

    def anotar(self, id_oficio, tipo, descripcion, antes=None, despues=None, razon=None):
        self.conn.execute(
            """INSERT INTO historial_cambios (id_oficio, tipo_cambio, quien_cambio, descripcion,
                   valor_anterior, valor_nuevo, razon, fecha_cambio) VALUES (?,?,?,?,?,?,?,?)""",
            (id_oficio, tipo, self.responsable, descripcion, antes, despues, razon or None, ahora()))

    # Oficios

    def crear(self, d):
        """Guarda un oficio y le asigna el siguiente código del año."""
        valores = dict.fromkeys(EDITABLES + ("notas_iniciales", "importante", "es_disposicion"))
        valores.update(d)
        valores.update(
            anio=datetime.now().year, ahora=ahora(), responsable=self.responsable,
            prioridad=valores["prioridad"] or "MEDIA", importante=int(bool(valores["importante"])),
            es_disposicion=int(bool(valores["es_disposicion"])),
            fecha_creacion=valores["fecha_creacion"] or hoy(),
            hora_vencimiento=valores["hora_vencimiento"] or None)
        # El código se calcula dentro del INSERT para que dos altas a la vez no
        # reciban el mismo. Se compara como número: 1000 va después de 999.
        cursor = self.conn.execute(
            """INSERT INTO oficios (codigo_oficio, numero_oficio, remitente, destinatario, asunto,
                   descripcion, prioridad, importante, es_disposicion, fecha_creacion,
                   fecha_vencimiento, hora_vencimiento, usuario_responsable, notas_iniciales,
                   fecha_registro)
               SELECT printf('OF-%d-%03d', :anio,
                          COALESCE(MAX(CAST(substr(codigo_oficio, 9) AS INTEGER)), 0) + 1),
                      :numero_oficio, :remitente, :destinatario, :asunto, :descripcion, :prioridad,
                      :importante, :es_disposicion, :fecha_creacion, :fecha_vencimiento,
                      :hora_vencimiento, :responsable, :notas_iniciales, :ahora
               FROM oficios WHERE codigo_oficio LIKE printf('OF-%d-%%', :anio)""", valores)
        oficio = self.obtener(cursor.lastrowid)
        self.anotar(oficio["id_oficio"], "CREACION", f"Alta del oficio {oficio['codigo_oficio']}",
                    despues=oficio["asunto"])
        return oficio

    def obtener(self, id_oficio):
        return self._uno(OFICIO + " WHERE o.id_oficio = ?", (id_oficio,))

    def listar(self, texto="", estado="", prioridad="", remitente="", tipo_accion="", desde="",
               hasta="", importante=False, es_disposicion=False, incluir_archivados=False):
        condiciones, valores = [], []

        def filtrar(condicion, *nuevos):
            condiciones.append(condicion)
            valores.extend(nuevos)

        if estado == "CERRADO":
            filtrar("o.estado IN (?, ?)", *CERRADOS)
        elif estado:
            filtrar("o.estado = ?", estado)
        elif not incluir_archivados:
            filtrar("o.estado NOT IN (?, ?)", *CERRADOS)
        if texto:
            filtrar(_buscar_en("o.asunto", "o.remitente", "o.destinatario", "o.codigo_oficio", "o.numero_oficio",
                               "o.descripcion"), simple(texto))
        if prioridad:
            filtrar("o.prioridad = ?", prioridad)
        if remitente:
            filtrar("o.remitente = ?", remitente)
        if desde:
            filtrar("o.fecha_vencimiento >= ?", desde)
        if hasta:
            filtrar("o.fecha_vencimiento <= ?", hasta)
        if importante:
            filtrar("o.importante = 1")
        if es_disposicion:
            filtrar("o.es_disposicion = 1")
        if tipo_accion == "SIN_DECISION":
            filtrar("d.tipo_accion IS NULL")
        elif tipo_accion:
            filtrar("d.tipo_accion = ?", tipo_accion)

        donde = " WHERE " + " AND ".join(condiciones) if condiciones else ""
        return self._todos(OFICIO + donde + " ORDER BY o.fecha_vencimiento, o.id_oficio DESC", valores)

    def remitentes(self, solo_disposiciones=False):
        donde = "WHERE es_disposicion = 1" if solo_disposiciones else ""
        return [f[0] for f in self._todos(f"SELECT DISTINCT remitente FROM oficios {donde} ORDER BY remitente")]

    def editar(self, oficio, d, razon=None):
        """Guarda solo los campos que cambiaron y anota cada uno."""
        for campo in EDITABLES:
            antes, despues = oficio[campo] or "", d.get(campo, oficio[campo]) or ""
            if antes != despues:
                self.conn.execute(f"UPDATE oficios SET {campo} = ? WHERE id_oficio = ?",
                                  (despues or None, oficio["id_oficio"]))
                self.anotar(oficio["id_oficio"], "EDICION", "Cambió " + campo.replace("_", " "),
                            antes, despues, razon)

    def marcar(self, oficio, campo, valor):
        """Activa o quita una marca: importante o es_disposicion."""
        textos = {"importante": ("Marcado como importante", "Quitado de importantes"),
                  "es_disposicion": ("Marcado como disposición general", "Quitado de disposiciones generales")}
        self.conn.execute(f"UPDATE oficios SET {campo} = ? WHERE id_oficio = ?",
                          (int(valor), oficio["id_oficio"]))
        self.anotar(oficio["id_oficio"], "EDICION", textos[campo][0 if valor else 1])

    def silenciar(self, oficio, silenciar):
        self.conn.execute("UPDATE oficios SET alerta_silenciada = ? WHERE id_oficio = ?",
                          (ahora() if silenciar else None, oficio["id_oficio"]))
        self.anotar(oficio["id_oficio"], "EDICION", "Alerta silenciada" if silenciar else "Alerta reactivada")

    def archivar(self, oficio, motivo="Oficio archivado"):
        self.conn.execute("UPDATE oficios SET estado = 'ARCHIVADO', fecha_archivado = ? WHERE id_oficio = ?",
                          (ahora(), oficio["id_oficio"]))
        self.anotar(oficio["id_oficio"], "ARCHIVADO", motivo, oficio["estado"], "ARCHIVADO")

    def restaurar(self, oficio):
        estado = "PROCESADO" if oficio["accion_vigente"] in ("DELEGO", "CUMPLIRA") else "PENDIENTE"
        self.conn.execute("UPDATE oficios SET estado = ?, fecha_archivado = NULL WHERE id_oficio = ?",
                          (estado, oficio["id_oficio"]))
        self.anotar(oficio["id_oficio"], "RESTAURADO", "Oficio restaurado", oficio["estado"], estado)

    def cumplir(self, oficio, prueba):
        """Anota la prueba de cumplimiento y archiva el oficio."""
        self.conn.execute(
            """UPDATE disposiciones SET prueba_cumplimiento = ?, fecha_actualizacion = ?
               WHERE id_disposicion = (SELECT MAX(id_disposicion) FROM disposiciones WHERE id_oficio = ?)""",
            (prueba, ahora(), oficio["id_oficio"]))
        self.anotar(oficio["id_oficio"], "ENTREGA", "Marcado como cumplido", despues=prueba)
        if oficio["estado"] not in CERRADOS:
            self.archivar(oficio, "Archivado al cumplirse")

    def historial(self, id_oficio):
        return self._todos("SELECT * FROM historial_cambios WHERE id_oficio = ? ORDER BY id_cambio DESC", (id_oficio,))

    # Documentos

    def guardar_principal(self, id_oficio, ruta):
        self.conn.execute("UPDATE oficios SET ruta_pdf = ? WHERE id_oficio = ?", (ruta, id_oficio))

    def agregar_anexo(self, id_oficio, orden, archivo):
        self.conn.execute(
            """INSERT INTO anexos (id_oficio, nombre_archivo, ruta_archivo, tipo_archivo, tamano_kb,
                   orden, fecha_subida) VALUES (?,?,?,?,?,?,?)""",
            (id_oficio, archivo["nombre"], archivo["ruta"], archivo["tipo"], archivo["kb"], orden, ahora()))

    def anexos(self, id_oficio):
        return self._todos("SELECT * FROM anexos WHERE id_oficio = ? ORDER BY orden", (id_oficio,))

    def siguiente_anexo(self, id_oficio):
        return self._uno("SELECT COALESCE(MAX(orden), 0) + 1 FROM anexos WHERE id_oficio = ?", (id_oficio,))[0]

    def quitar_anexo(self, anexo):
        self.conn.execute("DELETE FROM anexos WHERE id_anexo = ?", (anexo["id_anexo"],))
        self.anotar(anexo["id_oficio"], "EDICION", f"Anexo eliminado: {anexo['nombre_archivo']}")

    # Decisiones

    def decidir(self, oficio, d):
        """Agrega una decisión. Las anteriores se conservan."""
        tipo = d["tipo_accion"]
        self.conn.execute(
            """INSERT INTO disposiciones (id_oficio, tipo_accion, delegado_a, cargo_delegado,
                   fecha_delegacion, fecha_cumplimiento_planificada, quien_tomo_decision,
                   fecha_decision, observaciones, fecha_actualizacion) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (oficio["id_oficio"], tipo, d.get("delegado_a"), d.get("cargo_delegado"),
             d.get("fecha_delegacion"), d.get("fecha_cumplimiento_planificada"), self.responsable,
             d.get("fecha_decision") or hoy(), d.get("observaciones"), ahora()))
        estado = "CANCELADO" if tipo == "CANCELADO" else "PROCESADO"
        self.conn.execute("UPDATE oficios SET estado = ? WHERE id_oficio = ?", (estado, oficio["id_oficio"]))
        textos = {"DELEGO": f"Delegado a {d.get('delegado_a')}", "CUMPLIRA": "Lo cumplirá el responsable",
                  "CANCELADO": "Oficio cancelado"}
        self.anotar(oficio["id_oficio"], "DECISION", textos[tipo], razon=d.get("observaciones"))

    def decisiones(self, id_oficio):
        """Todas las decisiones de un oficio. La primera es la vigente."""
        return self._todos("SELECT * FROM disposiciones WHERE id_oficio = ? ORDER BY id_disposicion DESC", (id_oficio,))

    def decisiones_vigentes(self, texto="", tipo_accion="", delegado_a="", desde="", hasta="",
                            incluir_archivados=False):
        condiciones, valores = [], []
        if not incluir_archivados:
            condiciones.append("o.estado <> 'ARCHIVADO'")
        if texto:
            condiciones.append(_buscar_en("o.asunto", "o.codigo_oficio", "d.delegado_a", "d.observaciones"))
            valores.append(simple(texto))
        for condicion, valor in (("d.tipo_accion = ?", tipo_accion), ("d.delegado_a = ?", delegado_a),
                                 ("d.fecha_decision >= ?", desde), ("d.fecha_decision <= ?", hasta)):
            if valor:
                condiciones.append(condicion)
                valores.append(valor)
        donde = " WHERE " + " AND ".join(condiciones) if condiciones else ""
        return self._todos(
            """SELECT d.*, o.codigo_oficio, o.asunto, o.importante, o.estado, o.fecha_vencimiento
               FROM oficios o JOIN disposiciones d ON d.id_disposicion =
                   (SELECT MAX(id_disposicion) FROM disposiciones WHERE id_oficio = o.id_oficio)"""
            + donde + " ORDER BY d.fecha_decision DESC, d.id_disposicion DESC", valores)

    def todas_las_decisiones(self):
        return self._todos("""SELECT d.*, o.codigo_oficio, o.asunto FROM disposiciones d
                              JOIN oficios o USING (id_oficio) ORDER BY d.id_disposicion""")

    def delegados(self):
        """Trabajo delegado vigente por persona y cuánto sigue pendiente."""
        return self._todos(
            """SELECT d.delegado_a, MAX(d.cargo_delegado) AS cargo, COUNT(*) AS total,
                      SUM(COALESCE(d.prueba_cumplimiento, '') = '') AS pendientes
               FROM oficios o JOIN disposiciones d ON d.id_disposicion =
                   (SELECT MAX(id_disposicion) FROM disposiciones WHERE id_oficio = o.id_oficio)
               WHERE d.tipo_accion = 'DELEGO' AND o.estado <> 'ARCHIVADO'
               GROUP BY d.delegado_a ORDER BY pendientes DESC, total DESC, d.delegado_a""")

    def destinatarios(self):
        return self._todos(
            """SELECT destinatario, COUNT(*) AS total, SUM(importante) AS importantes FROM oficios
               WHERE estado <> 'ARCHIVADO' GROUP BY destinatario ORDER BY total DESC, destinatario""")

    # Tareas que se repiten

    def guardar_tarea(self, d, id_tarea=None):
        valores = [d.get(c) or None for c in CAMPOS_TAREA]
        if id_tarea is None:
            marcas = ",".join("?" * (len(CAMPOS_TAREA) + 1))
            self.conn.execute(f"INSERT INTO procedimientos ({','.join(CAMPOS_TAREA)}, fecha_registro) "
                              f"VALUES ({marcas})", valores + [ahora()])
        else:
            cambios = ", ".join(f"{c} = ?" for c in CAMPOS_TAREA)
            self.conn.execute(f"UPDATE procedimientos SET {cambios} WHERE id_procedimiento = ?", valores + [id_tarea])

    def existe_tarea(self, d):
        """Una misma actividad puede repetirse en días distintos."""
        return self._uno(
            """SELECT 1 FROM procedimientos WHERE activo = 1 AND actividad = ? AND tipo = ?
               AND dia_semana IS ? AND dia_mes IS ?""",
            (d["actividad"], d["tipo"], d.get("dia_semana"), d.get("dia_mes"))) is not None

    def tarea(self, id_tarea):
        return self._uno("SELECT * FROM procedimientos WHERE id_procedimiento = ?", (id_tarea,))

    def tareas(self):
        """Tareas activas: primero las semanales, de lunes a domingo."""
        def orden(t):
            dia = DIAS.index(t["dia_semana"]) if t["dia_semana"] in DIAS else 7
            return (t["tipo"] != "SEMANAL", dia if t["tipo"] == "SEMANAL" else t["dia_mes"] or 32,
                    t["hora_maxima"] or "", t["actividad"])
        return sorted(self._todos("SELECT * FROM procedimientos WHERE activo = 1"), key=orden)

    def desactivar_tarea(self, id_tarea):
        self.conn.execute("UPDATE procedimientos SET activo = 0 WHERE id_procedimiento = ?", (id_tarea,))

    def cumplir_tarea(self, id_tarea, periodo):
        self.conn.execute(
            """INSERT INTO procedimiento_cumplimientos (id_procedimiento, periodo, fecha_cumplido)
               VALUES (?,?,?) ON CONFLICT (id_procedimiento, periodo) DO NOTHING""", (id_tarea, periodo, ahora()))

    def deshacer_tarea(self, id_tarea, periodo):
        self.conn.execute("DELETE FROM procedimiento_cumplimientos WHERE id_procedimiento = ? AND periodo = ?",
                          (id_tarea, periodo))

    def cumplidas(self, periodos):
        marcas = ",".join("?" * len(periodos))
        return {tuple(f) for f in self._todos(
            f"SELECT id_procedimiento, periodo FROM procedimiento_cumplimientos WHERE periodo IN ({marcas})", periodos)}
