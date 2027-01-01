// How she moves: at rest the eyes go first, the head after them, the shoulders last; the hair comes behind. While the
// hands or the head are on their way the eyes stay where they were, they go over when the movement is nearly done.
const m = { lean: 0, turn: 0, shrug: 0, breath: 0, yaw: 0, pitch: 0, roll: 0, lid: 0, smile: 0, brow: 0, frown: 0, blush: 0, eyeX: 0, eyeY: 0, sink: 0, drop: 0, give: 0, liftL: 0, liftR: 0, hair: [0, 0] };
const mouths = { mouth_half: 0, mouth_ah: 0, mouth_ee: 0, mouth_oh: 0 };
const PACE = { eyeX: 60, eyeY: 60, yaw: 230, pitch: 200, roll: 280, turn: 420, lean: 480, shrug: 200, lid: 110, smile: 200, brow: 130, frown: 130, blush: 500, sink: 420, drop: 420, give: 70, liftL: 260, liftR: 260 };
const speed = Object.fromEntries(Object.keys(PACE).map(k => [k, 0])), hairSpeed = [0, 0];
let aim = m, before = 0, frames = 0, blinkAt = 1500, look = { x: -.7, y: .2, until: 0 }, gaze = { x: 0, y: 0 }, bob = 0;
const rnd = (a, b) => a + Math.random() * (b - a);
// a critically damped spring: starts softly, arrives without a jerk
function toward(k, goal, dt) { const w = 2000 / PACE[k] / 1000, a = w * w * (goal - m[k]) - 2 * w * speed[k]; speed[k] += a * dt; m[k] += speed[k] * dt; }
// She looks at the viewer or at the table; on the table the eyes go from card to card. A far look comes with a blink.
let card = { x: 0, y: 0, until: 0 };
function glance(now) {
  if (now > card.until) card = { x: rnd(-.16, .16), y: rnd(-.14, .16), until: now + rnd(450, 1500) };
  if (now < look.until) return;
  const viewer = speech ? Math.random() < .7 : Math.random() < .3, was = look.x;
  look = viewer ? { x: rnd(-.12, .2), y: rnd(-.1, .1), until: now + rnd(1800, 4200) } : { x: rnd(-1, -.5), y: rnd(-.05, .5), until: now + rnd(2200, 5200), cards: true };
  if (Math.abs(look.x - was) > .5 && Math.random() < .6) blinkAt = now + 40;
}
function move(now, dt) {
  glance(now); const s = now / 1000, g = gestureNow(now), talk = speech ? 1 : 0;
  bob += (talk - bob) * Math.min(1, dt / 350);
  const gx = g.lookX ?? look.x, gy = g.lookY ?? look.y, seek = (g.lookX === undefined ? look.cards : gx < -.6) ? card : { x: 0, y: 0 };
  const busy = now - posture.from < 100 || limbs.some(l => l.way && l.way.t < .8 * l.way.time) || Math.abs(speed.sink) > .09 || Math.abs((g.sink || 0) - m.sink) > 25;
  if (!busy) gaze = { x: gx + seek.x, y: gy + seek.y };
  const goal = {
    eyeX: gaze.x * 11, eyeY: gaze.y * 5, yaw: gx * .75 + .12 * Math.sin(s * .5) + (g.yaw || 0), pitch: gy * .7 + .75 * beatLate - .2 * bob + .05 * Math.sin(s * .6) + (g.pitch || 0),
    turn: gx * .62 + .16 * Math.sin(s * .41 + 1) + bob * .12 * Math.sin(s * 1.7) + (g.turn || 0),
    lean: gx * .022 + .006 * Math.sin(s * .33) + (g.lean || 0), roll: -gx * .012 + .008 * Math.sin(s * .47 + 2) + bob * .012 * Math.sin(s * 1.9) + (g.roll || 0),
    shrug: g.shrug || 0, lid: g.lid || 0, smile: g.smile || 0, brow: (g.brow || 0) + .55 * beat * beat, frown: g.frown || 0, blush: g.blush || 0, sink: g.sink || 0, drop: g.drop || 0, give: g.give || 0, liftL: Math.max(g.prop || 0, step(1690, 1350, limbs[0].at.y)), liftR: step(1690, 1350, limbs[1].at.y)
  };
  aim = { ...m, ...goal };
  for (let i = 0; i < 4; i++) for (const k in PACE) toward(k, goal[k], dt / 4);
  m.breath = .5 + .5 * Math.sin(s * 1.5); moveArms(now, dt, armsNow(now, dt));
  const push = speed.yaw * 9 + speed.turn * 30 + speed.lean * 900 + speed.roll * 300;   // px per ms at the ends of the hair
  for (let i = 0; i < 2; i++) {
    hairSpeed[i] += ((.12 * Math.sin(s * (i ? 1.1 : .8) + i) - push * (i ? 6 : 9) - m.hair[i]) * (i ? 34 : 24) - hairSpeed[i] * 4.6) * dt / 1000; m.hair[i] += hairSpeed[i] * dt / 1000;
  }
}
function blink(now) {   // 0 open, 1 shut
  if (now > blinkAt + 210) blinkAt = now + (Math.random() < .15 ? 180 : rnd(2200, 6000));
  const t = now - blinkAt; return t < 0 ? 0 : t < 70 ? t / 70 : t < 110 ? 1 : Math.max(0, 1 - (t - 110) / 100);
}
function draw(now) {
  requestAnimationFrame(draw); if (now - before < 26) return;   // the video has 30 frames a second, more only takes them from it
  const dt = Math.min(50, now - before); before = now; frames++;
  const mouth = mouthNow() || gestureNow(now).mouth;
  for (const k in mouths) { const d = dt / (mouth === k ? 45 : 70); mouths[k] += Math.max(-d, Math.min(d, (mouth === k ? 1 : 0) - mouths[k])); }
  move(now, dt); const b = blink(now), at = BOXES, lid = m.lid; m.lid = Math.min(1, lid + b * (1 - lid));
  begin(m); const shut = Math.max(0, (m.lid - .8) / .2);
  for (const n of ['back_hair', 'collar_back', 'neck', 'coat']) layer(n, at[n]);
  drawUpperArms(); layer('ears', at.ears);
  layer('face', at.face, { blush: m.blush }); layer('mouth', at.mouth, { show: 1 });
  layer('eyewhite', at.eyewhite); layer('irides', at.irides, { slip: [m.eyeX, m.eyeY], inEye: at.eyewhite });
  layer('eyelash', at.eyelash); layer('eyes_closed', at.eyes_closed, { show: shut });
  for (const k in mouths) layer(k, at[k], { show: mouths[k] });
  layer('eyebrow', at.eyebrow); layer('front_hair', at.front_hair);
  drawForearms(); m.lid = lid;
}
