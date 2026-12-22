-- Todo vive en un solo archivo SQLite. Para respaldarlo basta con copiarlo.

CREATE TABLE IF NOT EXISTS oficios (
    id_oficio           INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo_oficio       TEXT NOT NULL UNIQUE,               -- OF-2026-001
    numero_oficio       TEXT,
    remitente           TEXT NOT NULL,
    destinatario        TEXT NOT NULL,
    asunto              TEXT NOT NULL,
    descripcion         TEXT,
    prioridad           TEXT NOT NULL DEFAULT 'MEDIA',      -- ALTA, MEDIA o BAJA
    importante          INTEGER NOT NULL DEFAULT 0,
    es_disposicion      INTEGER NOT NULL DEFAULT 0,         -- 1 si es una norma general
    estado              TEXT NOT NULL DEFAULT 'PENDIENTE',  -- PENDIENTE, PROCESADO, ARCHIVADO o CANCELADO
    fecha_creacion      TEXT NOT NULL,                      -- AAAA-MM-DD
    fecha_vencimiento   TEXT NOT NULL,                      -- AAAA-MM-DD
    hora_vencimiento    TEXT,                               -- HH:MM, opcional
    ruta_pdf            TEXT,
    usuario_responsable TEXT,
    notas_iniciales     TEXT,
    alerta_silenciada   TEXT,                               -- cuándo se silenció
    fecha_registro      TEXT NOT NULL,
    fecha_archivado     TEXT
);

CREATE TABLE IF NOT EXISTS anexos (
    id_anexo       INTEGER PRIMARY KEY AUTOINCREMENT,
    id_oficio      INTEGER NOT NULL REFERENCES oficios(id_oficio) ON DELETE CASCADE,
    nombre_archivo TEXT NOT NULL,
    ruta_archivo   TEXT NOT NULL,
    tipo_archivo   TEXT,
    tamano_kb      INTEGER,
    orden          INTEGER,
    fecha_subida   TEXT NOT NULL
);

-- Decisiones tomadas sobre cada oficio. La vigente es la de mayor id: cambiar
-- de decisión agrega una fila y conserva las anteriores.
CREATE TABLE IF NOT EXISTS disposiciones (
    id_disposicion                 INTEGER PRIMARY KEY AUTOINCREMENT,
    id_oficio                      INTEGER NOT NULL REFERENCES oficios(id_oficio) ON DELETE CASCADE,
    tipo_accion                    TEXT NOT NULL,           -- DELEGO, CUMPLIRA o CANCELADO
    delegado_a                     TEXT,
    cargo_delegado                 TEXT,
    fecha_delegacion               TEXT,
    fecha_cumplimiento_planificada TEXT,
    quien_tomo_decision            TEXT,
    fecha_decision                 TEXT NOT NULL,
    observaciones                  TEXT,
    prueba_cumplimiento            TEXT,
    fecha_actualizacion            TEXT
);

CREATE TABLE IF NOT EXISTS historial_cambios (
    id_cambio      INTEGER PRIMARY KEY AUTOINCREMENT,
    id_oficio      INTEGER NOT NULL REFERENCES oficios(id_oficio) ON DELETE CASCADE,
    tipo_cambio    TEXT NOT NULL,
    quien_cambio   TEXT,
    descripcion    TEXT,
    valor_anterior TEXT,
    valor_nuevo    TEXT,
    razon          TEXT,
    fecha_cambio   TEXT NOT NULL
);

-- Tareas que se repiten cada semana o cada mes.
CREATE TABLE IF NOT EXISTS procedimientos (
    id_procedimiento  INTEGER PRIMARY KEY AUTOINCREMENT,
    actividad         TEXT NOT NULL,
    tipo              TEXT NOT NULL,                        -- SEMANAL o MENSUAL
    dia_semana        TEXT,
    dia_mes           INTEGER,
    hora_maxima       TEXT,
    plazo_revision    TEXT,
    encargado         TEXT,
    encargado_alterno TEXT,
    referencia        TEXT,
    medio             TEXT,
    activo            INTEGER NOT NULL DEFAULT 1,
    fecha_registro    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS procedimiento_cumplimientos (
    id_cumplimiento  INTEGER PRIMARY KEY AUTOINCREMENT,
    id_procedimiento INTEGER NOT NULL REFERENCES procedimientos(id_procedimiento) ON DELETE CASCADE,
    periodo          TEXT NOT NULL,                         -- 2026-W23 o 2026-06
    cumplido         INTEGER NOT NULL DEFAULT 1,
    fecha_cumplido   TEXT,
    observaciones    TEXT,
    UNIQUE (id_procedimiento, periodo)
);

CREATE INDEX IF NOT EXISTS idx_oficios_vencimiento ON oficios(fecha_vencimiento);
CREATE INDEX IF NOT EXISTS idx_disp_oficio         ON disposiciones(id_oficio);
CREATE INDEX IF NOT EXISTS idx_anexos_oficio       ON anexos(id_oficio);
CREATE INDEX IF NOT EXISTS idx_hist_oficio         ON historial_cambios(id_oficio);
