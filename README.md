# Gestor de Oficios

[![pruebas](https://github.com/jjsoftwarecreations/gestor-oficios/actions/workflows/pruebas.yml/badge.svg)](https://github.com/jjsoftwarecreations/gestor-oficios/actions/workflows/pruebas.yml)

Programa de escritorio para llevar los documentos que llegan a una oficina: qué pidieron, quién lo atiende y cuándo vence. Funciona sin internet y guarda todo en la propia computadora.

**Offline desktop app that tracks incoming letters, decisions and deadlines.** [More in English](#in-english)

![Demostración: se abre un oficio urgente, se delega a una persona y queda registrado](docs/demo.gif)

## Qué hace

- Registra cada oficio con su documento y hasta tres anexos, y los muestra dentro del programa.
- Avisa lo que está vencido o por vencer, con fecha y hora límite.
- Guarda la decisión tomada: delegar, cumplir o cancelar. Si cambia, conserva la anterior.
- Muestra cuánto trabajo tiene cada persona y cuánto le falta.
- Controla las tareas que se repiten cada semana o cada mes, y las carga desde Excel.
- Lleva un historial de cada cambio y exporta reportes a Excel.
- Hace una copia de seguridad por día.

![Un oficio abierto, con el documento, la decisión y los datos](docs/detalle.png)

## Pruébalo

Necesitas Python 3.10 o superior. La demostración usa datos inventados en una carpeta temporal y los borra al cerrar:

```bash
git clone https://github.com/jjsoftwarecreations/gestor-oficios
cd gestor-oficios
pip install -r requirements.txt
python demo.py
```

Para usarlo con tus propios datos en Windows, abre `ejecutar.bat`. Con `compilar.bat` se crea un `.exe` que no necesita Python.

El [manual de uso](docs/manual.md) explica cada pantalla.

## Cómo está organizado

```
gestor/datos.py       Base de datos SQLite e historial
gestor/alertas.py     Cálculo de urgencias y vencimientos
gestor/vistas.py      Páginas
gestor/archivos.py    Documentos adjuntos y respaldos
gestor/reportes.py    Archivos de Excel
gestor/importar.py    Carga de tareas desde Excel
escritorio.py         Ventana propia y ejecutable
demo.py               Datos inventados
```

Decisiones que vale la pena conocer:

- Cada cambio y su registro en el historial se guardan en la misma transacción. Si algo falla, no queda nada a medias.
- La urgencia se calcula al abrir la página, por eso no hace falta un servicio corriendo de fondo.
- El programa solo responde a tu computadora y rechaza los envíos que vienen de otras páginas web.

Está pensado para una sola persona en una sola computadora: no pide usuario ni contraseña.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```

Son 56 pruebas que recorren el programa de punta a punta. En GitHub corren en Windows y Linux con cada cambio.

## In English

Offline desktop app for tracking the letters and requests an office receives: what was asked, who handles it and when it is due. Built with Python, Flask and SQLite. It keeps every decision and change, warns about deadlines, handles weekly and monthly recurring tasks, and exports Excel reports. All sample data is made up.

---

© 2026 JJ Software Creations. Código publicado como muestra de trabajo. Todos los derechos reservados.
