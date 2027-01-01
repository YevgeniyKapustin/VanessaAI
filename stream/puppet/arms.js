// Her arms: a shoulder, an elbow, a wrist and the fingers. A pose says where they are, all of the arm at the left;
// the other arm is its mirror: x, y - the elbow; a - the forearm, 0 straight up, plus to the middle; len - how much of
// it is seen, less when it points at the viewer; hold - 1: the hand is where the head lies on it, at the point `on` of
// the face (x, y are then of a head held upright); bend, twist, tilt - the hand
// in the wrist (hand.js); f, t - the fingers and the thumb; z - nearer to the viewer.
const soft = t => { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); };
const step = (a, b, x) => soft((x - a) / (b - a));
const SHOULDER = [86, 1114], FORE = 600, WRIST = 72;
const ONE = ['x', 'y', 'len', 'a', 'hold', 'z', 'bend', 'twist', 'tilt'];
const flat = p => [...ONE.map(k => p[k] || 0), ...p.f, ...p.t];
// the elbow leads and stops first, then the wrist, the fingers come last: every part has its own share of the time
const SHARE = [1, 1, 1, 1.04, 1, 1, 1.16, 1.12, 1.16, ...[1.2, 1.24, 1.28, 1.32].flatMap(x => [x, x, x + .08]), 1.14, 1.14, 1.18, 1.18, 1.22, 1.22];
const flip = (l, x) => l.side < 0 ? x : 1030 - x;
const limb = (side, pose) => { const p = flat(pose); return { side, grip: [0, 0], haste: [0, 0], held: 0, met: 0, pose, p, v: p.map(() => 0), c: p.map(() => 0), way: null, at: { ...pose }, extra: { now: Array(ONE.length + 4).fill(0), left: Array(ONE.length + 4).fill(0), t: 0 } }; };

// From where it is, with the speed it has, to a pose in `time` seconds: it starts softly and stops softly, whenever it is sent on.
// A long swing of the forearm takes longer. HURRY: the share of the written time every way takes, less is faster.
const HURRY = .8;
function send(l, pose, time) {
  const goal = flat(pose), A = ONE.indexOf('a'); l.pose = pose; time *= HURRY * (1 + .32 * Math.max(0, Math.abs(goal[A] - l.p[A]) - 1));
  l.way = { t: 0, time, parts: goal.map((g, i) => {
    const D = time * SHARE[i], p = l.p[i], v = l.v[i], c = l.c[i], h = g - p - v * D - c * D * D / 2, hv = -v - c * D, hc = -c;
    return { D, g, k: [p, v, c / 2, (10 * h - 4 * hv * D + hc * D * D / 2) / D ** 3, (-15 * h + 7 * hv * D - hc * D * D) / D ** 4, (6 * h - 3 * hv * D + hc * D * D / 2) / D ** 5] };
  }) };
}
function follow(l, dt) {
  if (!l.way) return;
  const t = l.way.t += dt; let going = false;
  l.way.parts.forEach(({ D, g, k }, i) => {
    if (t >= D) { l.p[i] = g; l.v[i] = l.c[i] = 0; return; } going = true;
    l.p[i] = k[0] + t * (k[1] + t * (k[2] + t * (k[3] + t * (k[4] + t * k[5])))); l.v[i] = k[1] + t * (2 * k[2] + t * (3 * k[3] + t * (4 * k[4] + t * 5 * k[5]))); l.c[i] = 2 * k[2] + t * (6 * k[3] + t * (12 * k[4] + t * 20 * k[5]));
  });
  if (!going) l.way = null;
}
const limbs = [-1, 1].map((side, i) => limb(side, REST[i]));
// where the shared bend of the body (scene.js) takes a point; head: 1 - it goes with the head
function carried(x, y, head = 0, b = m) {
  const body = 1 - head, a = b.roll * head, dx = x + b.yaw * 15 * head - 515, dy = y + b.pitch * 12 * head - 930;
  let qx = 515 + dx * Math.cos(a) - dy * Math.sin(a), qy = 930 + dx * Math.sin(a) + dy * Math.cos(a) + b.drop * head;
  const u = Math.max(-1, Math.min(1, (qx - 515) / 470)), low = head ? 1 : 1 - step(1100, 1700, qy);
  qx += b.turn * (50 - 34 * u * u * body); qy += b.turn * 16 * u * low * body;
  qy -= (b.shrug * (16 + 34 * step(.2, .75, Math.abs(u)) * body) + (b.liftL * step(.15, .7, -u) + b.liftR * step(.15, .7, u)) * 30 * body + b.breath * 5) * low;
  qy += b.sink + b.give;
  const l = b.lean, ex = qx - 515, ey = qy - PIVOT;
  return [515 + ex * Math.cos(l) - ey * Math.sin(l), PIVOT + ex * Math.sin(l) + ey * Math.cos(l) + 14];
}
// The hand comes first to the place where the head is going to lie (`aim` in motion.js), the head then comes down on
// it. When the arm goes away, it goes from where it was: it does not follow the head any more.
function gripped(l, dt) {
  const on = l.pose.on; if (!on) { l.haste = l.haste.map((v, i) => { l.grip[i] += v * dt; return v * Math.exp(-dt / .09); }); return; }
  const [x, y] = carried(on[0], on[1], 1, aim), to = [(x - on[0]) * -l.side, y - on[1]]; if (l.at.hold < .03) { l.grip = to; l.haste = [0, 0]; return; }
  const w = 2 / (.07 + .25 * l.held * (l.way ? 1 - soft(l.way.t / .9) : 0)), fade = Math.exp(-w * dt);
  to.forEach((g, i) => { const far = l.grip[i] - g, go = (l.haste[i] + w * far) * dt; l.haste[i] = (l.haste[i] - w * go) * fade; l.grip[i] = g + (far + go) * fade; });
}
// What is added to the pose at this moment - a wave, a beat, a breath. When its source changes in the middle of a move
// (`of`), the rest of the old one fades away.
const FADE = 380, extra = more => [...ONE.map(k => more[k] || 0), ...(more.f || [0, 0, 0, 0])];
function added(l, { more = {}, of }, dt) {
  const now = extra(more), e = l.extra; if (of !== e.of) { e.left = e.now.map((x, i) => x - now[i]); e.of = of; e.t = 0; }
  e.t += dt; const k = 1 - soft(e.t / FADE); return e.now = now.map((x, i) => x + e.left[i] * k);
}
// wanted: for each arm { pose, time, more, of }
function moveArms(now, dt, wanted) {
  const s = now / 1000;
  limbs.forEach((l, i) => {
    const w = wanted[i], more = added(l, w, dt); if (w.pose !== l.pose) { l.held = step(.03, .5, l.at.hold || 0); send(l, w.pose, w.time); } follow(l, dt / 1000);
    // hands that touch breathe as one
    l.met += ((l.pose.meet || 0) - l.met) * Math.min(1, dt / 260);
    const p = l.p, idle = i * 2.1 * (1 - l.met), calm = 1 - .6 * l.met, at = l.at; ONE.forEach((k, n) => { at[k] = p[n] + more[n]; });
    at.a += calm * .012 * Math.sin(s * .7 + idle); at.bend += calm * .025 * Math.sin(s * .9 + idle + 1); at.y += 2.5 * Math.sin(s * 1.5 + idle);
    const free = n => more[ONE.length + n] + calm * .022 * Math.sin(s * (.8 + n * .07) + idle + n * 1.3);
    at.fingers = [0, 1, 2, 3].map(n => [p[9 + n * 3], p[10 + n * 3] + free(n), p[11 + n * 3] + free(n) * .8]); at.thumb = p.slice(21, 27); gripped(l, dt / 1000);
  });
}
function joints(l) {
  const s = carried(flip(l, SHOULDER[0]), SHOULDER[1]), e = [flip(l, l.at.x), l.at.y], long = FORE * l.at.len, a = l.at.a * -l.side;
  const w = [e[0] + long * Math.sin(a), e[1] - long * Math.cos(a)], hold = Math.max(0, Math.min(1.1, l.at.hold));
  w[0] += l.grip[0] * -l.side * hold; w[1] += l.grip[1] * hold;
  return { s, e, w, a: Math.atan2(w[0] - e[0], e[1] - w[1]) };
}
// The sleeve is one strip of cloth from the shoulder to the cuff, bent round at the elbow. When the forearm comes up
// right in front of the upper arm there is no bend to be seen: both parts end round at the elbow, one over the other (`tuck`).
const ROWS = 72, HALF = 41, FOLD = [26, 56];                                        // the rows up to HALF are the upper arm, they are drawn under the hair
function sleeve({ side }, { s, e, w }, from, to) {
  const T = SLEEVE, up = [e[0] - s[0], e[1] - s[1]], fo = [w[0] - e[0], w[1] - e[1]], U = Math.hypot(...up) || 1, F = Math.hypot(...fo) || 1;
  const d1 = [up[0] / U, up[1] / U], d2 = [fo[0] / F, fo[1] / F], swing = Math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1[0] * d2[0] + d1[1] * d2[1]), cross = swing * -side, sharp = Math.abs(swing) / Math.PI;
  const bow = Math.min(95, U * .45, F * .45), whole = T.over + T.upper + T.fore, tuck = step(1.8, 2.6, Math.abs(swing)), xy = [], uv = [], mix2 = (a, b, k) => a + (b - a) * k;
  const mid = T.sides[Math.round((T.over + T.upper) / whole * (T.sides.length - 1))], round = (mid[1] - mid[0]) / 2;
  for (let i = 0; i <= ROWS; i++) {
    let p, d, v, bend = 0, cap = 1;
    if (i <= FOLD[0]) { const t = i / FOLD[0] * (T.over + U - bow) - T.over; p = [s[0] + d1[0] * t, s[1] + d1[1] * t]; d = d1; v = t < 0 ? T.over + t : T.over + t / U * T.upper; }
    else if (i < FOLD[1]) {
      const q = (i - FOLD[0]) / (FOLD[1] - FOLD[0]), k = 1 - q, A = [e[0] - d1[0] * bow, e[1] - d1[1] * bow], B = [e[0] + d2[0] * bow, e[1] + d2[1] * bow];
      p = [k * k * A[0] + 2 * q * k * e[0] + q * q * B[0], k * k * A[1] + 2 * q * k * e[1] + q * q * B[1]];
      const fore = q >= .5, side = fore ? 1 : -1, k2 = Math.abs(2 * q - 1), along = (round + bow) * k2 * k2 - round, own = fore ? d2 : d1;
      p = [0, 1].map(j => mix2(p[j], e[j] + own[j] * along * side, tuck)); cap = mix2(1, along < 0 ? Math.sqrt(Math.max(0, 1 - (along / round) ** 2)) : 1, tuck);
      const z = swing * mix2(soft(q), fore ? 1 : 0, tuck), c = Math.cos(z), n = Math.sin(z); d = [d1[0] * c - d1[1] * n, d1[0] * n + d1[1] * c];
      v = T.over + T.upper + side * mix2(k2 * bow, along, tuck) * (fore ? T.fore / F : T.upper / U); bend = Math.sin(Math.PI * q) * (1 - tuck);
    } else { const t = bow + (i - FOLD[1]) / (ROWS - FOLD[1]) * (F - bow - 12); p = [e[0] + d2[0] * t, e[1] + d2[1] * t]; d = d2; v = T.over + T.upper + t / F * T.fore; }
    const at = v / whole * (T.sides.length - 1), n = Math.min(T.sides.length - 2, Math.floor(at)), mix = at - n;
    let [L, R] = [0, 1].map(k => T.sides[n][k] * (1 - mix) + T.sides[n + 1][k] * mix);
    // a bent elbow is narrower than the arm, the cloth of the inner side is pressed together
    const outer = 1 - .24 * sharp * bend, inner = 1 - .8 * sharp * bend; if (cross < 0) { L *= outer; R *= inner; } else { R *= outer; L *= inner; }
    L *= cap; R *= cap;
    for (let c = 0; c <= 4; c++) { const off = (L - T.edge + (R - L + 2 * T.edge) * c / 4) * -side; xy.push(p[0] + d[1] * off, p[1] - d[0] * off); uv.push(c / 4, v / whole); }
  }
  strip('sleeve', xy, uv, 5, from, to);
}
// the painted end of the sleeve, hung on the wrist; mirrored for the arm at the right
function cuff(name, l, { w: [x, y], a }) {
  const [w, h, jx, jy] = ARMS[name], side = l.side < 0 ? 1 : -1;
  layer(name, [x - jx * side, y - jy, w * side, h], { kind: 8, hand: [jx / w, jy / h, a, 0] });
}
function handOf(l, { w, a }) {
  const u = [Math.sin(a), -Math.cos(a)], q = l.at;
  return skeleton(q, { x: w[0] + u[0] * WRIST, y: w[1] + u[1] * WRIST, z: q.z, a: a * -l.side + q.bend, side: l.side, from: [w[0] - u[0] * 24, w[1] - u[1] * 24] });
}
function drawUpperArms() { for (const l of limbs) sleeve(l, joints(l), 0, HALF); }
function drawForearms() {
  const two = [limbs[1], limbs[0]].map(l => ({ l, j: joints(l) })), cloth = ({ l, j }) => { sleeve(l, j, FOLD[0], ROWS); cuff('cuff_near', l, j); };
  // raised hands near each other are one body: their fingers go between each other
  if (limbs.every(l => l.at.a < .95) && Math.hypot(two[0].j.w[0] - two[1].j.w[0], two[0].j.w[1] - two[1].j.w[1]) < 700) {
    for (const { l, j } of two) cuff('cuff_far', l, j); drawHands(two.map(({ l, j }) => handOf(l, j))); two.forEach(cloth); return;
  }
  for (const it of two) { cuff('cuff_far', it.l, it.j); drawHands([handOf(it.l, it.j)], step(.6, 1, it.l.at.hold)); cloth(it); }
}
