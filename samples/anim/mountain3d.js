// A basketball half court in three dimensions, drawn on a plain canvas: one hexagonal column a spot.
// Shared by the shot-mountain samples; it needs shared.js, which is loaded just before it.
//
// The page fills three lists, one entry a spot, then calls draw():
//   hgt  the column's height in feet (below zero: a pit of that depth in the floor)
//   cut  1 where the column is cut off at the cap (drawn with a white ring)
//   val  points per shot, which sets the color
// The court is in feet: the hoop at (0, 0), y running out towards half court, z up.
function makeMountain(o) {
  const cv = o.canvas, ctx = cv.getContext('2d'), HX = o.hexes, NH = HX.length, RAD = o.radius;
  const RIMZ = o.cap + 1.2, INK = '#1F2933', MISS = '#9AA1A9', H = o.height || 500;
  // A view: which way the camera looks (az, el), how close (zoom), and what it looks at (tx, ty, in feet
  // from the middle of the floor).
  const HOME = { az: -0.5, el: 0.52, zoom: 1, tx: 0, ty: 0 }, FLAT = { az: 0, el: 1.5, zoom: 1, tx: 0, ty: 0 };
  const cam = Object.assign({}, HOME), VIEW = Object.keys(HOME);
  const TARGET = [0, 13.6, 1.5], DIST = 78;
  const eye = [0, 0, 0], rt = [0, 0], up = [0, 0, 0], fw = [0, 0, 0], PT = [0, 0, 0];
  const hgt = new Float32Array(NH), val = new Float32Array(NH), cut = new Uint8Array(NH), depth = new Float32Array(NH);
  const order = Array.from({ length: NH }, (_, h) => h);
  const m = { hgt, cut, val, cam, HOME, FLAT, hover: -1, arcsOn: true, INK };
  let W = 0, F = 1, CXs = 0, CYs = 0, last = null;

  // ---- Color: points per shot, blue below one point, gray at one, orange-red above.
  const RAMP = [[0.7, 31, 95, 168], [0.85, 143, 176, 217], [1.0, 218, 221, 226], [1.15, 232, 165, 131], [1.3, 184, 67, 26]];
  function rampAt(v, out) {
    v = clamp(v, RAMP[0][0], RAMP[4][0]);
    let k = 0;
    while (k < 3 && v > RAMP[k + 1][0]) k++;
    const a = RAMP[k], b = RAMP[k + 1], t = (v - a[0]) / (b[0] - a[0]);
    out[0] = lerp(a[1], b[1], t); out[1] = lerp(a[2], b[2], t); out[2] = lerp(a[3], b[3], t);
    return out;
  }
  const shade = (c, f) => 'rgb(' + Math.round(c[0] * f) + ',' + Math.round(c[1] * f) + ',' + Math.round(c[2] * f) + ')';
  m.color = v => shade(rampAt(v, [0, 0, 0]), 1);

  // ---- The camera.
  function aim(sway) {
    const flat = clamp((cam.el - HOME.el) / (FLAT.el - HOME.el), 0, 1);
    // While the seasons run, the view swings a little: the movement is what lets the eye judge heights.
    const az = cam.az + (REDUCED ? 0 : 0.38 * sway * (1 - flat) / cam.zoom);
    const ce = Math.cos(cam.el), se = Math.sin(cam.el), sa = Math.sin(az), ca = Math.cos(az);
    eye[0] = TARGET[0] + cam.tx + DIST * ce * sa; eye[1] = TARGET[1] + cam.ty + DIST * ce * ca; eye[2] = TARGET[2] + DIST * se;
    fw[0] = -ce * sa; fw[1] = -ce * ca; fw[2] = -se;
    rt[0] = -ca; rt[1] = sa;
    up[0] = -sa * se; up[1] = -ca * se; up[2] = ce;
    F = DIST * lerp(Math.min(W / 66, H / 34), Math.min(W / 54, H / 43), flat) * cam.zoom;
    CXs = W * 0.5; CYs = H * lerp(0.6, 0.5, flat);
  }
  function proj(x, y, z) {
    const dx = x - eye[0], dy = y - eye[1], dz = z - eye[2];
    const zc = dx * fw[0] + dy * fw[1] + dz * fw[2], s = F / zc;
    PT[0] = CXs + (dx * rt[0] + dy * rt[1]) * s;
    PT[1] = CYs - (dx * up[0] + dy * up[1] + dz * up[2]) * s;
    PT[2] = zc;
    return PT;
  }
  m.resize = function () {
    const dpr = window.devicePixelRatio || 1;
    W = cv.clientWidth;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };

  // ---- The floor and its lines.
  const BASE = -5.25, FAR = 33.5, R3 = 23.75, C3 = Math.sqrt(R3 * R3 - 22 * 22), A3 = Math.atan2(C3, 22);
  function ring(cx, cy, r, a0, a1, n, z) {
    const out = [];
    for (let k = 0; k <= n; k++) { const a = lerp(a0, a1, k / n); out.push([cx + r * Math.cos(a), cy + r * Math.sin(a), z || 0]); }
    return out;
  }
  const EDGE = [[-25, BASE], [25, BASE], [25, FAR], [-25, FAR]];
  const THREE_LINE = [[22, BASE], [22, C3]].concat(ring(0, 0, R3, A3, Math.PI - A3, 48), [[-22, C3], [-22, BASE]]);
  const LINES = [
    [[-25, FAR], [-25, BASE], [25, BASE], [25, FAR]],
    [[-8, BASE], [-8, 13.75], [8, 13.75], [8, BASE]],
    ring(0, 13.75, 6, 0, Math.PI, 24),
    ring(0, 0, 4, 0, Math.PI, 20),
    THREE_LINE,
  ];
  const HOOP = ring(0, 0, 0.75, 0, 2 * Math.PI, 24, RIMZ);
  const BOARD = [[-3, -1.25, RIMZ - 1], [3, -1.25, RIMZ - 1], [3, -1.25, RIMZ + 2.5], [-3, -1.25, RIMZ + 2.5]];
  function trace3(pts, close) {
    ctx.beginPath();
    for (let k = 0; k < pts.length; k++) {
      const p = proj(pts[k][0], pts[k][1], pts[k][2] || 0);
      k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]);
    }
    if (close) ctx.closePath();
  }
  function drawFloor() {
    trace3(EDGE, true); ctx.fillStyle = C.soft; ctx.fill();
    ctx.strokeStyle = '#C3C9D0'; ctx.lineWidth = 1.5; ctx.lineJoin = 'round';
    LINES.forEach(l => { trace3(l); ctx.stroke(); });
    ctx.setLineDash([4, 5]); trace3([[-25, FAR], [25, FAR]]); ctx.stroke(); ctx.setLineDash([]);
    trace3(BOARD, true); ctx.fillStyle = 'rgba(255,255,255,.7)'; ctx.fill(); ctx.strokeStyle = MISS; ctx.stroke();
  }

  // ---- The columns: one hexagon a spot, drawn from the back of the view to the front.
  const CORN = [], NORM = [], LIGHT = [];
  for (let k = 0; k < 6; k++) {
    const a = Math.PI / 6 + k * Math.PI / 3, n = a + Math.PI / 6;
    CORN.push([RAD * 0.92 * Math.cos(a), RAD * 0.92 * Math.sin(a)]);
    NORM.push([Math.cos(n), Math.sin(n)]);
    LIGHT.push(0.6 + 0.26 * Math.max(0, Math.cos(n) * 0.6 + Math.sin(n) * 0.8));   // sides are darker than tops
  }
  const tx = new Float32Array(6), ty = new Float32Array(6), bx = new Float32Array(6), by = new Float32Array(6), col = [0, 0, 0];
  function corners(h) {
    const x = HX[h][0], y = HX[h][1], zt = Math.max(hgt[h], 0), zb = Math.min(hgt[h], 0);
    for (let k = 0; k < 6; k++) {
      let p = proj(x + CORN[k][0], y + CORN[k][1], zt); tx[k] = p[0]; ty[k] = p[1];
      p = proj(x + CORN[k][0], y + CORN[k][1], zb); bx[k] = p[0]; by[k] = p[1];
    }
  }
  const facing = (h, k) => NORM[k][0] * (eye[0] - HX[h][0]) + NORM[k][1] * (eye[1] - HX[h][1]) > 0;
  function topPath() {
    ctx.beginPath(); ctx.moveTo(tx[0], ty[0]);
    for (let k = 1; k < 6; k++) ctx.lineTo(tx[k], ty[k]);
    ctx.closePath();
  }
  // A pit: seen through its opening in the floor, the bottom and the walls on the far side, in shadow.
  function drawPit(h) {
    ctx.save(); topPath(); ctx.clip();
    ctx.fillStyle = shade(col, 0.58); ctx.fillRect(0, 0, W, H);
    for (let k = 0; k < 6; k++) {
      if (facing(h, k)) continue;
      const j = (k + 1) % 6;
      ctx.beginPath(); ctx.moveTo(tx[k], ty[k]); ctx.lineTo(tx[j], ty[j]); ctx.lineTo(bx[j], by[j]); ctx.lineTo(bx[k], by[k]);
      ctx.closePath();
      ctx.fillStyle = ctx.strokeStyle = shade(col, LIGHT[k] * 0.88); ctx.fill(); ctx.stroke();
    }
    ctx.beginPath(); ctx.moveTo(bx[0], by[0]);
    for (let k = 1; k < 6; k++) ctx.lineTo(bx[k], by[k]);
    ctx.closePath(); ctx.fillStyle = shade(col, 0.96); ctx.fill();
    ctx.restore();
    topPath(); ctx.strokeStyle = shade(col, 0.6); ctx.stroke();
  }
  function drawColumns() {
    ctx.lineWidth = 0.6; ctx.lineJoin = 'round';
    for (let n = 0; n < NH; n++) {
      const h = order[n];
      if (hgt[h] === 0) continue;
      corners(h); rampAt(val[h], col);
      if (hgt[h] < 0) { drawPit(h); continue; }
      for (let k = 0; k < 6; k++) {
        if (!facing(h, k)) continue;
        const j = (k + 1) % 6;
        ctx.beginPath(); ctx.moveTo(bx[k], by[k]); ctx.lineTo(bx[j], by[j]); ctx.lineTo(tx[j], ty[j]); ctx.lineTo(tx[k], ty[k]);
        ctx.closePath();
        ctx.fillStyle = ctx.strokeStyle = shade(col, LIGHT[k]); ctx.fill(); ctx.stroke();
      }
      topPath(); ctx.fillStyle = shade(col, 1); ctx.fill(); ctx.strokeStyle = shade(col, 0.86); ctx.stroke();
      if (cut[h]) {   // a white ring on top marks a column that is cut off
        let mx = 0, my = 0;
        for (let k = 0; k < 6; k++) { mx += tx[k] / 6; my += ty[k] / 6; }
        ctx.beginPath();
        for (let k = 0; k < 6; k++) ctx.lineTo(lerp(mx, tx[k], 0.55), lerp(my, ty[k], 0.55));
        ctx.closePath(); ctx.strokeStyle = '#fff'; ctx.lineWidth = 1.4; ctx.stroke(); ctx.lineWidth = 0.6;
      }
    }
  }

  // ---- The arcs: each one is a real shot [x, y, made, spot], flying from its spot to the hoop.
  // Where an arc starts is real. How high it flies is drawn for illustration.
  const V = [0, 0, 0];
  const startZ = a => (a[3] >= 0 ? Math.max(hgt[a[3]], 0) : 0);
  function arcAt(a, q, z0) {
    V[0] = a[0] * (1 - q); V[1] = a[1] * (1 - q);
    V[2] = z0 + (RIMZ - z0) * q + 4 * (1.5 + 0.24 * Math.hypot(a[0], a[1])) * q * (1 - q);
    return proj(V[0], V[1], V[2]);
  }
  function arcPath(a, q0, q1) {
    const z0 = startZ(a), n = Math.max(2, Math.ceil((q1 - q0) * 16));
    for (let s = 0; s <= n; s++) {
      const p = arcAt(a, lerp(q0, q1, s / n), z0);
      s ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]);
    }
  }
  // The paths already flown, faint: made in ink, missed in gray.
  function traces(list, alpha, upTo) {
    for (const made of [0, 1]) {
      ctx.beginPath();
      for (let k = 0; k < list.length; k++) {
        const q = upTo ? upTo(k) : 1;
        if (list[k][2] === made && q > 0) arcPath(list[k], 0, Math.min(q, 1));
      }
      ctx.strokeStyle = made ? INK : MISS; ctx.globalAlpha = alpha * (made ? 0.5 : 0.38); ctx.lineWidth = made ? 1.1 : 1; ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }
  const LAUNCH = 0.6, FLIGHT = 0.28, TAIL = 0.4;
  // from: the arcs at rest; to: the arcs that fly as t runs from 0 to 1 (and are at rest when it gets there).
  function drawArcs(from, to, t, alpha) {
    if (!m.arcsOn || alpha <= 0.01 || !from) return;
    ctx.lineCap = 'round';
    if (t < 1e-6 || !to || to === from) { traces(from, alpha); return; }
    if (t < 0.12) traces(from, alpha * (1 - t / 0.12));
    const n = to.length, when = k => (t - k / n * LAUNCH) / FLIGHT;
    traces(to, alpha, when);
    for (let k = 0; k < n; k++) {
      const a = to[k], q = when(k);
      if (q <= 0 || q >= 1 + TAIL) continue;
      const made = a[2] === 1;
      ctx.strokeStyle = made ? INK : MISS;
      ctx.globalAlpha = alpha * (made ? 0.95 : 0.9); ctx.lineWidth = 1.8;
      ctx.beginPath(); arcPath(a, Math.max(0, q - TAIL), Math.min(q, 1)); ctx.stroke();
      if (q < 1) {
        const p = arcAt(a, q, startZ(a)), x = p[0], y = p[1];
        ctx.globalAlpha = alpha;
        ctx.beginPath(); ctx.arc(x, y, 3.4, 0, 2 * Math.PI); ctx.fillStyle = '#fff'; ctx.fill();
        ctx.beginPath(); ctx.arc(x, y, 2.4, 0, 2 * Math.PI); ctx.fillStyle = made ? INK : MISS; ctx.fill();
      }
    }
    ctx.globalAlpha = 1;
  }

  function label(text, x, y, z) {
    const p = proj(x, y, z), px = p[0], py = p[1];
    ctx.font = '600 13px "Source Sans 3", "Segoe UI", system-ui, sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.lineWidth = 4; ctx.strokeStyle = 'rgba(255,255,255,.92)'; ctx.lineJoin = 'round';
    ctx.strokeText(text, px, py);
    ctx.fillStyle = C.text; ctx.fillText(text, px, py);
  }

  // f.sway: -1 to 1, how far the view has swung;
  // f.from, f.to, f.t: the arcs (see drawArcs); f.arcs: how strongly the arcs show (1 by default).
  m.draw = function (f) {
    last = f;
    aim(f.sway || 0);
    ctx.clearRect(0, 0, W, H);
    for (let h = 0; h < NH; h++) depth[h] = proj(HX[h][0], HX[h][1], 0)[2];
    order.sort((a, b) => depth[b] - depth[a]);
    drawFloor();
    drawColumns();
    // The three-point line again, faintly, so it can still be found under the columns.
    ctx.strokeStyle = 'rgba(31,41,51,.34)'; ctx.lineWidth = 1.2; ctx.setLineDash([5, 4]);
    trace3(THREE_LINE); ctx.stroke(); ctx.setLineDash([]);
    if (m.hover >= 0 && hgt[m.hover] !== 0) { corners(m.hover); topPath(); ctx.strokeStyle = INK; ctx.lineWidth = 1.6; ctx.stroke(); }
    trace3(HOOP, true); ctx.strokeStyle = INK; ctx.lineWidth = 1.6; ctx.stroke();
    drawArcs(f.from, f.to, f.t || 0, f.arcs === undefined ? 1 : f.arcs);
    (o.labels || []).forEach(l => label(l[0], l[1], l[2], l[3]));
  };
  m.redraw = () => { if (last) m.draw(last); };

  // ---- Hover: which column or pit is under the pointer, front ones first.
  function inside(xs, ys, x, y) {
    let hit = false;
    for (let a = 0, b = xs.length - 1; a < xs.length; b = a++) {
      if ((ys[a] > y) !== (ys[b] > y) && x < (xs[b] - xs[a]) * (y - ys[a]) / (ys[b] - ys[a]) + xs[a]) hit = !hit;
    }
    return hit;
  }
  function pick(x, y) {
    for (let n = NH - 1; n >= 0; n--) {
      const h = order[n];
      if (hgt[h] === 0) continue;
      corners(h);
      if (inside(tx, ty, x, y)) return h;
      if (hgt[h] < 0) continue;
      for (let k = 0; k < 6; k++) {
        const j = (k + 1) % 6;
        if (facing(h, k) && inside([bx[k], bx[j], tx[j], tx[k]], [by[k], by[j], ty[j], ty[k]], x, y)) return h;
      }
    }
    return -1;
  }

  // ---- Turning the court.
  let dragFrom = null, viewToken = null;
  m.viewTo = function (to, ms) {
    if (viewToken) viewToken.dead = true;
    const my = viewToken = { dead: false }, from = Object.assign({}, cam);
    tween(ms || 700, e => { VIEW.forEach(k => { cam[k] = lerp(from[k], to[k], e); }); m.redraw(); }, my);
  };
  function unhover() {
    if (o.onLeave) o.onLeave();
    if (m.hover >= 0) { m.hover = -1; m.redraw(); }
  }
  cv.addEventListener('pointerdown', ev => {
    if (viewToken) viewToken.dead = true;
    if (o.onGrab) o.onGrab();
    dragFrom = { x: ev.clientX, y: ev.clientY, az: cam.az, el: cam.el };
    cv.setPointerCapture(ev.pointerId); cv.classList.add('drag'); unhover();
  });
  cv.addEventListener('pointermove', ev => {
    if (dragFrom) {
      cam.az = clamp(dragFrom.az + (ev.clientX - dragFrom.x) * 0.008, -1.35, 1.35);
      cam.el = clamp(dragFrom.el + (ev.clientY - dragFrom.y) * 0.006, 0.22, FLAT.el);
      if (o.onTilt) o.onTilt(cam.el > 1.4);
      m.redraw();
      return;
    }
    const b = cv.getBoundingClientRect(), h = pick(ev.clientX - b.left, ev.clientY - b.top);
    if (h < 0) { unhover(); return; }
    if (h !== m.hover) { m.hover = h; m.redraw(); }
    if (o.onHover) o.onHover(h, ev);
  });
  function endDrag() { dragFrom = null; cv.classList.remove('drag'); }
  cv.addEventListener('pointerup', endDrag);
  cv.addEventListener('pointercancel', endDrag);
  cv.addEventListener('pointerleave', () => { if (!dragFrom) unhover(); });

  m.resize();
  return m;
}

// ---- The guided camera. While the seasons play, it flies to a close-up at each stop the page names and
// back out when play moves on; after the last season it visits one more close-up, then returns.
// It only ever moves the camera because Play was pressed, and it lets go the moment the viewer grabs the court.
const SHOTS = {
  rim: { az: -0.3, el: 0.56, zoom: 1.95, tx: 0, ty: -15.5, tag: 'Close-up: at the rim' },
  paint: { az: 0.35, el: 0.54, zoom: 1.9, tx: 0, ty: -9, tag: 'Close-up: the paint' },
  mid: { az: -0.85, el: 0.46, zoom: 1.7, tx: 6, ty: -4, tag: 'Close-up: the mid-range' },
  three: { az: 0.45, el: 0.4, zoom: 1.7, tx: 0, ty: 4.5, tag: 'Close-up: the three-point line' },
};
// o.count: how many frames; o.stops: { frame: shot name }; o.finale: the shot after the last frame;
// o.button: the on/off switch; o.tag: where the close-up's name is shown.
function makeGuide(m, o) {
  let on = !REDUCED, shot = 'home', base = null, was = false, seen = 0, wait = null;
  function go(name) {
    if (name === shot || (name !== 'home' && m.cam.el > 1.4)) return;   // never out of the top view
    if (shot === 'home') base = Object.assign({}, m.cam);               // where to come back to
    shot = name;
    m.viewTo(name === 'home' ? base : SHOTS[name], name === 'home' ? 1700 : 1300);
    o.tag.textContent = name === 'home' ? o.tag.textContent : SHOTS[name].tag;
    o.tag.classList.toggle('on', name !== 'home');
  }
  function drop() { if (wait) wait.dead = true; wait = null; }
  function show() {
    o.button.classList.toggle('on', on); o.button.setAttribute('aria-pressed', on);
  }
  const g = {
    // How long playback should stop on a frame for its close-up, in milliseconds.
    hold: n => (on && o.stops[n] ? 4400 : 0),
    update(pos, playing) {
      const n = Math.round(pos), exact = Math.abs(pos - n) < 1e-6;
      if (on) {
        if (playing) { drop(); go(exact && o.stops[n] ? o.stops[n] : 'home'); }
        else if (was && seen > o.count - 1.5 && pos >= o.count - 1 && o.finale) {
          drop();
          const my = wait = { dead: false };
          go(o.finale);
          sleep(4400, my).then(() => { if (!my.dead) { wait = null; go('home'); } });
        } else if (!wait) go('home');
      }
      was = playing; seen = pos;
    },
    // The viewer took the camera: stop guiding and leave the view where they put it.
    release() {
      drop();
      shot = 'home'; o.tag.classList.remove('on');
      on = false; show();
    },
  };
  o.button.addEventListener('click', () => {
    if (on) { drop(); go('home'); }
    on = !on; show();
  });
  if (REDUCED) o.button.style.display = 'none';
  show();
  return g;
}

// The styles the shot-mountain pages share, and the tooltip that follows the pointer.
const MOUNTAIN_CSS = `
  .wrap { position: relative; }
  .grid { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr); gap: 22px; align-items: start; }
  @media (max-width: 760px) { .grid { grid-template-columns: 1fr; } }
  .stage { position: relative; }
  #scene { width: 100%; height: 500px; display: block; cursor: grab; touch-action: none; }
  #shot { position: absolute; left: 8px; top: 8px; background: rgba(255,255,255,.92); border: 1px solid #DDE1E6;
          border-radius: 6px; padding: 3px 10px; font-size: 13px; font-weight: 600; opacity: 0; transition: opacity .4s;
          pointer-events: none; }
  #shot.on { opacity: 1; }
  #scene.drag { cursor: grabbing; }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 22px; align-items: flex-start; color: #6B7480; font-size: 13px; margin-top: 4px; }
  .ramp { width: 160px; height: 10px; border-radius: 3px; margin-top: 4px;
          background: linear-gradient(90deg, #1F5FA8, #8FB0D9, #DADDE2, #E8A583, #B8431A); }
  .ticks { display: flex; justify-content: space-between; width: 160px; font-size: 11.5px; font-variant-numeric: tabular-nums; }
  .key i { display: inline-block; width: 18px; height: 0; border-top: 2px solid #1F2933; vertical-align: middle; margin: 0 5px 0 0; }
  .key i.miss { border-top-color: #9AA1A9; margin-left: 12px; }
  .small { color: #6B7480; font-size: 12.5px; margin: 6px 0 0; }
  .zrow { display: grid; grid-template-columns: 14px 1fr 104px 74px; align-items: center; gap: 8px;
          padding: 6px 0 5px; border-bottom: 1px solid #ECEEF1; }
  .sw { width: 12px; height: 12px; border-radius: 3px; display: inline-block; }
  .zname { font-weight: 600; }
  .zval { font-size: 26px; font-weight: 700; font-variant-numeric: tabular-nums; text-align: right; line-height: 1.1; }
  .zsub { grid-column: 2 / 5; color: #6B7480; font-size: 13px; margin-top: -3px; }
  .zhead { color: #6B7480; font-size: 13px; margin: 8px 0 0; }
  #note { color: #1F2933; min-height: 63px; margin: 10px 0 0; }
  #tip { position: absolute; pointer-events: none; background: #fff; border: 1px solid #DDE1E6; border-radius: 6px;
         padding: 6px 9px; font-size: 13px; line-height: 1.45; box-shadow: 0 2px 8px rgba(0,0,0,.08);
         display: none; white-space: nowrap; z-index: 2; }
  .seg { display: inline-flex; }
  .seg button { border-radius: 0; margin-left: -1px; min-width: 0; padding: 6px 13px; }
  .seg button:first-child { border-radius: 6px 0 0 6px; margin-left: 0; }
  .seg button:last-child { border-radius: 0 6px 6px 0; }
  details { margin-top: 10px; font-size: 13.5px; color: #6B7480; }
  summary { cursor: pointer; }
  table { border-collapse: collapse; margin-top: 6px; font-variant-numeric: tabular-nums; }
  th, td { padding: 2px 9px; text-align: right; border-bottom: 1px solid #ECEEF1; color: #1F2933; }
  th { font-weight: 600; vertical-align: bottom; }
  th:first-child, td:first-child { text-align: left; }
`;
document.head.appendChild(Object.assign(document.createElement('style'), { textContent: MOUNTAIN_CSS }));

function showTip(ev, html) {
  const tip = $('tip'), b = $('wrap').getBoundingClientRect();
  tip.innerHTML = html; tip.style.display = 'block';
  let x = ev.clientX - b.left + 14;
  if (x + tip.offsetWidth > b.width) x = ev.clientX - b.left - tip.offsetWidth - 14;
  tip.style.left = x + 'px'; tip.style.top = (ev.clientY - b.top + 14) + 'px';
}
function hideTip() { $('tip').style.display = 'none'; }
