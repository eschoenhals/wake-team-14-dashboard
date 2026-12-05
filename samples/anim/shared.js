// Helpers every animation sample shares. DATA is set just above this script.
const C = { accent: '#1F5FA8', neutral: '#B4BAC1', text: '#1F2933', grid: '#ECEEF1',
            soft: '#F4F6F8', muted: '#6B7480', dim: '#8A929B', off: '#DDE1E6' };
// Viewers who ask their device for less motion get the final frame at once.
const REDUCED = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
const $ = id => document.getElementById(id);
const lerp = (a, b, t) => a + (b - a) * t;
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const ease = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const linear = t => t;
const seasonLabel = s => s + '-' + String(s + 1).slice(-2);
// +3.2, −1.1, and a plain 0.0 for anything that rounds to zero.
const signed = (v, d) => {
  const r = Math.abs(v).toFixed(d);
  return (+r === 0 ? '' : v > 0 ? '+' : '−') + r;
};
const commas = v => Math.round(v).toLocaleString('en-US');

function sleep(ms, token) {
  return new Promise(res => setTimeout(res, REDUCED || (token && token.dead) ? 0 : ms));
}

// Runs step(0..1) over ms. A token marked dead stops it (Pause, or a new action).
function tween(ms, step, token, easing) {
  easing = easing || ease;
  return new Promise(res => {
    if (token && token.dead) { res(); return; }
    if (REDUCED || ms <= 0) { step(1); res(); return; }
    const t0 = performance.now();
    function frame(now) {
      if (token && token.dead) { res(); return; }
      const t = clamp((now - t0) / ms, 0, 1);
      step(easing(t));
      if (t < 1) requestAnimationFrame(frame); else res();
    }
    requestAnimationFrame(frame);
  });
}

function svg(tag, attrs, parent, text) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const k in attrs) el.setAttribute(k, attrs[k]);
  if (text !== undefined) el.textContent = text;
  if (parent) parent.appendChild(el);
  return el;
}

function mix(a, b, t) {
  const pa = [1, 3, 5].map(i => parseInt(a.slice(i, i + 2), 16));
  const pb = [1, 3, 5].map(i => parseInt(b.slice(i, i + 2), 16));
  return 'rgb(' + pa.map((v, i) => Math.round(lerp(v, pb[i], t))).join(',') + ')';
}

// One frame per season, first to last; a season with no games is a gap frame.
function buildFrames(rows) {
  const by = new Map(rows.map(r => [r.season, r]));
  const out = [];
  for (let s = rows[0].season; s <= rows[rows.length - 1].season; s++) {
    out.push(by.get(s) || { season: s, label: seasonLabel(s), gap: true, note: 'No games on file' });
  }
  return out;
}

// A measure's value at a position between frames; a gap holds the last value.
function seriesAt(frames, key, pos) {
  const i = clamp(Math.floor(pos), 0, frames.length - 1);
  const a = frames[i], b = frames[Math.min(i + 1, frames.length - 1)];
  if (a.gap) { let k = i; while (k > 0 && frames[k].gap) k--; return frames[k][key]; }
  if (b.gap) return a[key];
  return lerp(a[key], b[key], pos - i);
}

// Play / Pause / Replay through `count` frames, with an optional slider.
// The page opens on the last frame, so the finished figures are always there.
function makePlayer(o) {
  const count = o.count, button = o.button, slider = o.slider;
  let pos = count - 1, token = null, playing = false, played = false;
  function set(p) { pos = p; o.render(p); if (slider) slider.value = Math.round(p); }
  function label() {
    button.textContent = playing ? 'Pause' : (pos >= count - 1 && played ? 'Replay' : 'Play');
  }
  function stop() { if (token) token.dead = true; playing = false; label(); }
  async function play() {
    if (playing) { stop(); return; }
    if (pos >= count - 1) set(0);
    const my = token = { dead: false };
    playing = true; played = true; label();
    set(REDUCED ? count - 1 : pos);
    while (!my.dead && pos < count - 1) {
      const from = Math.floor(pos + 1e-6);
      const atFrame = pos - from < 1e-6;
      // A stop on the way (pauseAt) or, where a page asks for one, before the first step (holdAtStart).
      const ask = from > 0 ? o.pauseAt : o.holdAtStart;
      const hold = atFrame && ask ? ask(from) : 0;
      if (hold) await sleep(hold, my);
      if (my.dead) break;
      const start = pos;
      await tween(o.stepMs * (from + 1 - start), t => set(lerp(start, from + 1, t)), my, linear);
    }
    if (!my.dead) { playing = false; set(count - 1); label(); }
  }
  button.addEventListener('click', play);
  if (slider) {
    slider.min = 0; slider.max = count - 1; slider.step = 1;
    slider.addEventListener('input', () => { stop(); set(+slider.value); label(); });
  }
  set(count - 1); label();
  return { play, stop, set, playing: () => playing };
}
