// What she can show, by the names of her stickers. Things out of nowhere are left out: no notebook, no popcorn, no
// hearts and stars around. `face` is what the body and the face do. `arms` - for each arm the ways it goes: [when it
// starts, how long it takes, where to]; `more` is added on the way: a wave, a squeeze. Time is in seconds.
const sway = (t, f, a) => a * Math.sin(t * f * 2 * Math.PI);
const after = (t, from) => Math.max(0, t - from);
const part = (t, a, b) => soft((t - a) / (b - a));                   // 0 before a, 1 after b
const during = (t, a, b, c, d) => part(t, a, b) * (1 - part(t, c, d));
// Weight: the head comes down on the hand or on the arms, they give way a little and come back, then it sinks slowly on.
const weight = t => t < 0 ? 0 : 38 * Math.exp(-4.6 * t) * Math.sin(8 * t), settling = t => t < 0 ? 0 : 16 * (1 - Math.exp(-.7 * t));
const propped = (t, end = 1e3) => { const k = during(t, .5, 1, end, end + .5); return { roll: -.21 * k, pitch: .5 * k, lean: -.05 * k, drop: 70 * k, sink: k * (225 + settling(t - 1.75)), give: k * weight(t - 1.75), prop: k }; };
// she lies down on her folded arms: a long breath out, and the head is on them
const lying = (t, end) => { const k = during(t, .75, 1.7, end, end + .7); return { roll: .2 * k, pitch: .9 * k, lean: .012 * k, drop: 290 * k, give: k * weight(t - 2.2), sink: k * (445 + settling(t - 2.2) + sway(t, .28, 7)) - 26 * during(t, .1, .6, .7, 1.2) }; };
// both arms the same way; the hand that lies on top goes up first and lies down last
const both = (...ways) => [0, 1].map(i => ways.map(([from, time, to], n) => [from + (n ? 0 : i * .09) - (to === REST ? i * .14 : 0), time, to]));
// the arms are folded: the one behind lies down first, the other comes over it and goes away first
const folding = (end, ...where) => [0, 1].map(i => [[i ? 0 : .3, 1, PLACE.folded(...where)], [end + (i ? .28 : 0), 1, REST]]);
const waving = t => during(t, .8, 1.3, 3.1, 3.6) * sway(t - .8, 1.45, .2);
// Four of them are poses rather than a movement: they can be held until shown again.
// `ending` - the time a pose starts letting go; a held one never does.
const HELD = { thinking: 1, tease: 1, weary: 1, embarrassment: 1 };
const FOREVER = 1e9;   // a thousand million seconds; a held pose lets go never
const ending = end => (shown && shown.held ? FOREVER : end);
const GESTURES = {
  // the hands go up apart and meet in the middle; a little squeeze, as a heart beats
  love: { long: 4.3, face: t => ({ lookX: .1, lookY: 0, smile: 1, lid: .28, brow: .25, roll: -.14, lean: -.01, pitch: .4 }),
    arms: both([0, .8, PLACE.apart], [.42, .85, PLACE.heart], [3.4, .6, PLACE.apart], [3.75, .95, REST]), more: t => ({ y: -9 * during(t, 1.4, 1.6, 3.1, 3.3) * Math.max(0, sway(t, 1.1, 1)) ** 4 }) },
  // she waves from the elbow, the hand comes after the arm
  greeting: { long: 3.8, face: t => ({ lookX: .1, lookY: 0, smile: .9, lid: .22, brow: .3, roll: -.12, lean: -.02 }),
    arms: [[[0, 1.05, PLACE.wave]], []], more: (t, i) => i ? {} : { a: waving(t), bend: 1.25 * waving(t - .08) - waving(t), f: [0, 1, 2, 3].map(n => .5 * waving(t - .1 - n * .02)) } },
  delight: { long: 4.1, face: t => ({ lookX: .15, lookY: -.5, roll: .09, sink: 40, mouth: t < 3 ? 'mouth_oh' : null, lid: -.16, brow: 1.15, pitch: -.35 + sway(t, 1.6, .1), shrug: .35 }),
    arms: both([0, .85, PLACE.near], [.55, .75, PLACE.clasp], [3.15, .6, PLACE.near], [3.5, .95, REST]) },
  irritation: { long: 4.6, face: t => ({ lookX: .35, lookY: t < 2.6 ? -3.8 : -.4, brow: .35, lid: .1, roll: .1, lean: .012, pitch: t < 2.6 ? -1 : -.2, mouth: t > .9 && t < 2.1 ? 'mouth_oh' : null, shrug: t < .9 ? .5 : 0 }),
    arms: folding(3.6, 1590, -6, .78), more: (t, i) => i ? {} : { f: [0, 1, 2, 3].map(n => .16 * during(t, 1.3, 1.6, 3.2, 3.6) * Math.max(0, sway(t - n * .07, 2.1, 1))) } },
  thinking: { long: 4.4, face: t => ({ lookX: .95, lookY: -1.1, frown: .55, brow: .25, roll: .1, lid: .08, pitch: -.15 + sway(t, .5, .1) }),
    arms: [[[0, 1.05, PLACE.chin]], []], more: (t, i) => i ? {} : { f: [.12 * during(t, 1.4, 1.8, ending(3.6), ending(4)) * Math.max(0, sway(t, .9, 1)), 0, 0, 0] } },
  // she shrinks, the head goes down between the shoulders; the fingertips touch, part a little and touch again
  embarrassment: { long: 4.3, face: t => ({ lookX: t % 1.7 < .8 ? -.5 : .15, lookY: t % 1.7 < .8 ? .7 : -.5, blush: 1, brow: .5, frown: -1.2, lid: .14, smile: -.35, shrug: 2.7, pitch: .9, roll: -.08, drop: 120, sink: 175 }),
    arms: h => both([0, .85, PLACE.shyly], [.5, .85, PLACE.shy], [h ? FOREVER : 3.5, .5, PLACE.shyly], [h ? FOREVER : 3.75, .95, REST]), more: t => ({ x: -26 * during(t, 1.4, 1.6, ending(3.2), ending(3.5)) * Math.max(0, sway(t - 1.4, .75, 1)) }) },
  whynot: { long: 3.2, face: t => ({ lookX: .1, lookY: 0, smile: .9, lid: .38, brow: .9, shrug: 1.6 * during(t, .2, .7, 2, 2.6), roll: -.13, lean: -.015 }),
    arms: both([0, 1.05, PLACE.shrug], [2.7, 1.05, REST]), more: t => ({ y: -22 * during(t, .6, 1, 1.9, 2.4) }) },
  // she leans with her cheek on the back of the hand
  tease: { long: 5.6, face: t => ({ lookX: .1, lookY: .1, smile: 1.1 * part(t, 1.2, 1.9), lid: .4, brow: t > 2.2 && t < 2.9 ? .8 : .1, ...propped(t, ending(4.4)) }), arms: h => [[[0, 1, PLACE.prop], [h ? FOREVER : 4.45, 1.1, REST]], []] },
  weary: { long: 6.4, face: t => ({ lookX: 0, lookY: .6, lid: part(t, .5, 1.5) * (1 - part(t, ending(5), ending(5.5))), brow: .2, frown: -.5, ...lying(t, ending(5)) }), arms: h => folding(h ? FOREVER : 5.2, 1716), more: t => ({ y: .7 * during(t, 2, 2.2, ending(4.8), ending(5.1)) * weight(t - 2.2) }) }
};
let shown = null;
// `hold` undefined - the way she shows it herself: the four poses stay until shown again; passing false (with a spoken phrase) - one go
function show(name, now = performance.now(), hold) {
  if (!GESTURES[name]) return false;
  if (hold === undefined && shown && shown.held && shown.name === name) { shown = null; return true; }   // the same held one again takes it off
  const lies = name === 'tease' && limbs[0].pose.on && m.sink > 150;                     // the head is on the hand already
  const held = hold === undefined ? !!HELD[name] : !!hold;
  shown = { name, from: now - (lies ? 1750 : 0), long: held ? 1e12 : GESTURES[name].long * 1000, held }; return true;
}
const showing = now => shown && now >= shown.from && now <= shown.from + shown.long;
// from one posture to the next in half a second: a head that was lying on the hand is lifted, it does not spring up
const POSTURE = ['roll', 'pitch', 'lean', 'drop', 'sink', 'prop']; let posture = { of: null, was: {}, from: 0, now: {} };
function gestureNow(now) {
  const of = showing(now) ? shown : habit, face = { ...(of === shown ? GESTURES[shown.name].face : habit.face)((now - of.from) / 1000) };
  if (of !== posture.of) posture = { of, was: posture.now, from: now, now: {} };
  const k = soft((now - posture.from) / 500); for (const n of POSTURE) posture.now[n] = face[n] = (posture.was[n] || 0) * (1 - k) + (face[n] || 0) * k;
  return face;
}

// What she does when nothing is shown. Mostly her hands are not seen: they are on the keys, under the edge of the picture.
// In talk she now and then puts a phrase into one movement, holds it and takes the hand away; the hand goes with the
// voice: a stressed word is a small push. In silence she watches the table and sometimes leans on her hand.
const LIE = { long: 1.9, arms: [] };
const TALK = [
  { long: 3.5, arms: [PLACE.offer] }, { long: 3.4, arms: [, PLACE.offer] }, { long: 3.4, arms: [PLACE.offer, PLACE.offer] }, { long: 3.4, arms: [PLACE.pinch] }, { long: 3, arms: [PLACE.one] },
  { long: 3.4, arms: [PLACE.there], face: () => ({ lookX: -.95, lookY: .2 }) }
];
const SITS = { long: 10, arms: [] }, QUIET = [
  SITS, SITS, SITS, SITS, SITS, { long: 8, arms: [PLACE.prop], face: propped },
  { long: 7, arms: [PLACE.fist], face: t => ({ lookX: -.9, lookY: .35, frown: .25, ...propped(t), roll: -.07 * part(t, .3, 1) }) }
];
function nextHabit(now, talk) {
  let next = LIE; const from = talk ? TALK : QUIET;
  // after her last word, and after the head was on the hand, the hands lie down first
  if (talk ? !habit.arms.length && Math.random() < .35 : !habit.talk && !habit.arms.some(a => a.on)) do next = from[Math.floor(Math.random() * from.length)]; while (next === habit.next && talk);
  // with every phrase and now and then in silence she sits a little differently
  const sits = { roll: rnd(-.035, .035), lean: rnd(-.014, .014), turn: rnd(-.22, .22), yaw: rnd(-.12, .12), sink: rnd(0, 26) }, face = next.face ? t => ({ ...sits, ...next.face(t) }) : () => sits;
  habit = { next, arms: next.arms, face, from: now, talk, until: now + next.long * 1000 * rnd(.85, 1.25) };
}
let habit = { arms: [], face: () => ({}), from: 0, until: 6000, talk: false }, beat = 0, beatLate = 0;
function armsNow(now, dt) {
  const talk = !!speech, s = now / 1000;
  beat += ((talk ? Math.min(1, loud / 26) : 0) - beat) * Math.min(1, dt / 90); beatLate += (beat - beatLate) * Math.min(1, dt / 110);
  if (showing(now)) {
    const g = GESTURES[shown.name], t = (now - shown.from) / 1000;
    const gArms = typeof g.arms === 'function' ? g.arms(!!shown.held) : g.arms;   // a held pose never lets go
    habit = { arms: [], face: () => ({}), from: 0, until: now + 2600, talk };                              // after it the hands lie down first
    return gArms.map((ways, i) => { const way = ways.filter(w => t >= w[0]).pop(), to = way ? way[2] : REST; return { pose: Array.isArray(to) ? to[i] : to, time: way ? way[1] : .9, more: g.more && g.more(t, i), of: shown }; });
  }
  if (now > habit.until || talk !== habit.talk) nextHabit(now, talk);
  return [0, 1].map(i => {
    const up = habit.arms[i], k = up ? 1 : .3;
    return { pose: up || REST[i], time: talk ? .95 : 1.3, of: up || talk, more: { a: -.09 * k * beat, y: -22 * k * beat, bend: .2 * k * beatLate * (up ? 1 : -.8), f: Array(4).fill(-.2 * k * beatLate) } };
  });
}
