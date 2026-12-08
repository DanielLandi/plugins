// Positive x is screen-right, positive y is forward. A small dead zone lets
// a thumb rest on the centre without starting a turn or reversing.
export function attachThumbstick(base) {
  const knob = base.firstElementChild;
  const axes = {x: 0, y: 0};
  let pointer = null;

  function release() {
    const previous = pointer;
    pointer = null;
    axes.x = axes.y = 0;
    knob.style.transform = '';
    base.classList.remove('held');
    if (previous !== null && base.hasPointerCapture(previous)) base.releasePointerCapture(previous);
  }

  function track(event) {
    if (event.pointerId !== pointer) return;
    const rect = base.getBoundingClientRect();
    const travel = Math.max(1, (Math.min(rect.width, rect.height) - knob.offsetWidth) / 2 - 4);
    const dx = (event.clientX - rect.left - rect.width / 2) / travel;
    const dy = (event.clientY - rect.top - rect.height / 2) / travel;
    const radius = Math.hypot(dx, dy);
    const reach = Math.min(radius, 1);
    const scale = Math.max(0, (reach - 0.13) / 0.87) / (radius || 1);
    axes.x = dx * scale;
    axes.y = -dy * scale;
    knob.style.transform = 'translate(' + dx / (radius || 1) * reach * travel + 'px,' +
      dy / (radius || 1) * reach * travel + 'px)';
  }

  base.addEventListener('pointerdown', event => {
    if (pointer !== null || event.button !== 0) return;
    event.preventDefault();
    pointer = event.pointerId;
    base.setPointerCapture(pointer);
    base.classList.add('held');
    track(event);
  });
  base.addEventListener('pointermove', track);
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture'])
    base.addEventListener(type, event => { if (event.pointerId === pointer) release(); });
  base.addEventListener('contextmenu', event => event.preventDefault());
  window.addEventListener('blur', release);
  document.addEventListener('visibilitychange', () => { if (document.hidden) release(); });
  return {axes, release};
}
