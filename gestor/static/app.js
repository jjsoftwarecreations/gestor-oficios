// Pide confirmación antes de las acciones que cierran o borran algo.
document.addEventListener('submit', evento => {
  const pregunta = evento.target.dataset.confirmar;
  if (pregunta && !confirm(pregunta)) evento.preventDefault();
});

// Muestra solo los campos que corresponden a la opción elegida. Los ocultos se
// desactivan para que no se envíen.
const opciones = document.querySelector('[data-opciones]');
if (opciones) {
  const actualizar = () => {
    const elegida = (opciones.querySelector('input:checked') || opciones.querySelector('select') || {}).value;
    for (const bloque of document.querySelectorAll('[data-solo]')) {
      const visible = bloque.dataset.solo.split(' ').includes(elegida);
      bloque.hidden = !visible;
      for (const campo of bloque.querySelectorAll('input, select')) campo.disabled = !visible;
    }
  };
  opciones.addEventListener('change', actualizar);
  actualizar();
}
