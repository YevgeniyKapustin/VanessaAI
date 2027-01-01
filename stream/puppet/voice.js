// Speech: the mouth follows the real sound.
const VOWEL = { а: 'ah', я: 'ah', э: 'ee', е: 'ee', и: 'ee', ы: 'ee', о: 'oh', ё: 'oh', у: 'oh', ю: 'oh', a: 'ah', e: 'ee', i: 'ee', y: 'ee', o: 'oh', u: 'oh' };
const shape = ch => VOWEL[ch] ? 'mouth_' + VOWEL[ch] : /[мбпmbp]/.test(ch) || !/\p{L}/u.test(ch) ? null : 'mouth_half';
let audio = null, meter = null, speech = null, loud = 0, last = Promise.resolve();
const sound = new Uint8Array(1024);
function letters(text, ends, length) {
  const out = []; let tag = false; const chars = [...text.toLowerCase()];
  chars.forEach((ch, i) => { if (ch === '[') tag = true; if (!tag) out.push([ends ? ends[i] : 0, shape(ch)]); if (ch === ']') tag = false; });
  if (!ends) out.forEach((x, i) => { x[0] = length * (i + 1) / out.length; });
  return out;
}
async function play(b64, text, ends) {
  if (!audio) { audio = new AudioContext(); meter = audio.createAnalyser(); meter.fftSize = 1024; meter.connect(audio.destination); }
  if (audio.state !== 'running') await Promise.race([audio.resume(), new Promise(r => setTimeout(r, 500))]);
  const spoken = await audio.decodeAudioData(Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer);
  const src = audio.createBufferSource(); src.buffer = spoken; src.connect(meter);
  speech = { from: audio.currentTime, letters: letters(text, ends, spoken.duration), i: 0 };
  src.start();
  const done = new Promise(r => { src.onended = r; setTimeout(r, spoken.duration * 1000 + 1500); }).then(() => { speech = null; });
  return { length: spoken.duration, done };
}
function mouthNow() {
  if (!speech) return null;
  const t = audio.currentTime - speech.from, l = speech.letters;
  while (speech.i < l.length - 1 && l[speech.i][0] < t) speech.i++;
  meter.getByteTimeDomainData(sound);
  let sum = 0; for (const x of sound) sum += (x - 128) ** 2;
  loud = Math.sqrt(sum / sound.length); return loud < 2.2 ? null : (l[speech.i] || [0, null])[1];
}
