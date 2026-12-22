# Manual de uso

## Registrar un oficio

1. Presiona **Nuevo oficio**.
2. Escribe el asunto, el remitente, el destinatario y la fecha en que vence.
3. Adjunta el documento principal. Si hace falta, agrega hasta tres anexos.
4. Presiona **Guardar oficio**. El código, como `OF-2026-014`, se asigna solo.

Se aceptan PDF, Word, Excel, imágenes y texto, hasta 50 MB por archivo.

## Saber qué es urgente

La primera página ordena los oficios por fecha de vencimiento y les pone una etiqueta:

| Etiqueta | Qué significa |
|---|---|
| Vencido | Pasó la fecha o la hora límite y nadie decidió |
| Crítico | Vence en 3 días o menos y nadie decidió |
| Próximo | Vence en 7 días o menos y nadie decidió |
| En plazo | Falta más de una semana |
| Gestionado | Ya tiene una decisión |

Los números de arriba también filtran: presiona **Vencidos** para ver solo esos.

Si ya sabes de un oficio y no quieres que siga en el aviso rojo, ábrelo y presiona **Silenciar alerta**. La etiqueta se mantiene.

## Decidir

Abre el oficio y presiona **Tomar decisión**. Puedes delegarlo, cumplirlo tú o cancelarlo. Si después cambias de opinión, toma otra decisión: la anterior queda guardada en el historial.

En **Personas** ves cuánto trabajo tiene cada quien y cuánto falta por cumplir.

## Cerrar un oficio

- **Marcar cumplido** lo cierra y anota que se cumplió.
- **Archivar** lo cierra sin marcarlo como cumplido.

Nada se borra. Los cerrados se ven con el número **Cerrados**, y desde ahí se pueden restaurar.

## Tareas que se repiten

Sirven para lo que se entrega cada semana o cada mes. El programa avisa el día que toca y vuelve a empezar solo en el siguiente período.

Para cargar muchas a la vez usa un Excel con una hoja `SEMANALES`, una `MENSUALES` o las dos. La primera fila lleva los títulos:

| Día | Actividad | Hora | Encargado | Alterno |
|---|---|---|---|---|
| Lunes | Enviar el resumen de ventas | 10:00 | Irene Cobo | Pablo Andrade |
| | Revisar el buzón de sugerencias | 15:00 | Pablo Andrade | |

Si dejas el día vacío, se usa el de la fila anterior. Volver a cargar el mismo archivo no duplica las tareas.

## Respaldos

Cada vez que abres el programa se guarda una copia de la base en `Datos/Backups`, una por día, y se conservan las últimas 20. Para llevarte todo a otra computadora, copia estos elementos:

- `oficios.db`
- la carpeta `Datos`

## Cambiar el nombre del responsable

Abre `config.json` con el Bloc de notas, cambia el nombre y vuelve a abrir el programa.
