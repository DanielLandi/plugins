import assert from 'node:assert/strict';
import {test} from 'node:test';
import {attachThumbstick} from './thumbstick.js';

test('thumbstick scales diagonal input, owns one touch and releases on interruptions', () => {
  globalThis.window = new EventTarget();
  globalThis.document = new EventTarget();
  const base = Object.assign(new EventTarget(), {
    firstElementChild: {offsetWidth: 40, style: {}},
    classList: {add() {}, remove() {}},
    getBoundingClientRect: () => ({left: 0, top: 0, width: 100, height: 100}),
    setPointerCapture(id) { this.captured = id; },
    hasPointerCapture(id) { return this.captured === id; },
    releasePointerCapture() { this.captured = null; },
  });
  const stick = attachThumbstick(base);
  function pointer(type, id, x = 50, y = 50) {
    base.dispatchEvent(Object.assign(new Event(type, {cancelable: true}), {
      pointerId: id, button: 0, clientX: x, clientY: y,
    }));
  }
  function neutral() {
    assert.equal(stick.axes.x, 0);
    assert.ok(stick.axes.y === 0);
  }
  pointer('pointerdown', 1, 51, 50);
  neutral();
  pointer('pointermove', 1, 50, 37);
  assert.ok(stick.axes.y > .35 && stick.axes.y < .5);
  pointer('pointermove', 1, 100, 0);
  assert.ok(Math.abs(stick.axes.x - Math.SQRT1_2) < 1e-6);
  assert.ok(Math.abs(stick.axes.y - Math.SQRT1_2) < 1e-6);
  pointer('pointerdown', 2);
  pointer('pointerup', 2);
  assert.ok(stick.axes.y > .7);
  pointer('pointercancel', 1);
  neutral();
  pointer('pointerdown', 3, 50, 90);
  assert.ok(Math.abs(stick.axes.y + 1) < 1e-6);
  pointer('lostpointercapture', 3);
  neutral();
  pointer('pointerdown', 4, 50, 10);
  window.dispatchEvent(new Event('blur'));
  neutral();
  pointer('pointerdown', 5, 50, 10);
  document.hidden = true;
  document.dispatchEvent(new Event('visibilitychange'));
  neutral();
  pointer('pointerdown', 6, 50, 10);
  pointer('pointerup', 6);
  neutral();
});
