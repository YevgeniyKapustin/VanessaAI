const ready = Promise.all(Object.entries(ART).map(([k, u]) => load(k, u))).then(() => { for (const n of [1, 2]) SKIN[n] = skinProgram(n); requestAnimationFrame(draw); });
window.vanessa = {
  ready, show, gestures: Object.keys(GESTURES), state: () => ({ frames, level: { ...mouths, lid: m.lid }, speaking: !!speech, sound: audio && audio.state, gesture: shown && shown.name }),
  // answers when the phrase begins, what she shows begins with it; the next phrase waits for the end of this one
  say: (b64, text, ends, name) => { const p = last.then(() => play(b64, text, ends)).then(x => { show(name, performance.now(), false); return x; }); last = p.then(x => x.done).catch(() => {}); return p.then(x => x.length); }
};
