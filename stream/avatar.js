// Vanessa over the game table. Runs before the page's own scripts; needs window.__vanessaArt (pictures as data URIs).
(() => {
  if (window.top !== window || window.vanessa) return;
  const ART = window.__vanessaArt; delete window.__vanessaArt;
  const OX = 274, OY = 336, N = 480, W = 1160, H = 1536;
  const pic = {}, level = { eyes_closed: 0, mouth_half: 0, mouth_ah: 0, mouth_ee: 0, mouth_oh: 0 };
  const VOWEL = { а: 'ah', я: 'ah', э: 'ee', е: 'ee', и: 'ee', ы: 'ee', о: 'oh', ё: 'oh', у: 'oh', ю: 'oh', a: 'ah', e: 'ee', i: 'ee', y: 'ee', o: 'oh', u: 'oh' };
  const shape = ch => VOWEL[ch] ? 'mouth_' + VOWEL[ch] : /[мбпmbp]/.test(ch) || !/\p{L}/u.test(ch) ? null : 'mouth_half';

  // ---- speech: the mouth follows the real sound
  let audio = null, meter = null, speech = null, last = Promise.resolve();
  const wave = new Uint8Array(1024);
  function letters(text, ends, length) {
    const out = []; let tag = false; const chars = [...text.toLowerCase()];
    chars.forEach((ch, i) => { if (ch === '[') tag = true; if (!tag) out.push([ends ? ends[i] : 0, shape(ch)]); if (ch === ']') tag = false; });
    if (!ends) out.forEach((x, i) => { x[0] = length * (i + 1) / out.length; });
    return out;
  }
  async function play(b64, text, ends) {
    if (!audio) { audio = new AudioContext(); meter = audio.createAnalyser(); meter.fftSize = 1024; meter.connect(audio.destination); }
    if (audio.state !== 'running') await Promise.race([audio.resume(), new Promise(r => setTimeout(r, 500))]);
    const sound = await audio.decodeAudioData(Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer);
    const src = audio.createBufferSource(); src.buffer = sound; src.connect(meter);
    speech = { from: audio.currentTime, letters: letters(text, ends, sound.duration), i: 0 };
    src.start();
    const done = new Promise(r => { src.onended = r; setTimeout(r, sound.duration * 1000 + 1500); }).then(() => {
      speech = null;
    });
    return { length: sound.duration, done };
  }
  function mouthNow() {
    if (!speech) return null;
    const t = audio.currentTime - speech.from, l = speech.letters;
    while (speech.i < l.length - 1 && l[speech.i][0] < t) speech.i++;
    meter.getByteTimeDomainData(wave);
    let sum = 0; for (const x of wave) sum += (x - 128) ** 2;
    return Math.sqrt(sum / wave.length) < 2.2 ? null : (l[speech.i] || [0, null])[1];
  }

  // ---- the box in the lower right corner; clicks go through it
  const box = document.createElement('div');
  box.id = 'vanessa'; box.setAttribute('aria-hidden', 'true');
  box.style.cssText = 'position:fixed;right:0;bottom:0;height:56vh;aspect-ratio:1160/1536;pointer-events:none;z-index:2147483000';
  const c = document.createElement('canvas'); c.width = 870; c.height = 1152;
  c.style.cssText = 'width:100%;height:100%;display:block';
  box.append(c);
  const put = () => { if (document.documentElement && !box.isConnected) document.documentElement.append(box); };
  put(); document.addEventListener('DOMContentLoaded', put); setInterval(put, 1000);

  // ---- the drawing on a grid: the shader bends it
  const gl = c.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: true });
  const VS = `attribute vec2 p;uniform vec4 m;uniform vec2 h;varying vec2 uv;
float bell(float x,float w){return exp(-x*x/(w*w));}
void main(){uv=p/vec2(1024.,1536.);vec2 q=p;
 float head=1.-smoothstep(750.,1010.,p.y);
 float front=bell(p.x-515.,165.)*bell(p.y-600.,215.);
 q.x+=m.x*(9.*head+17.*front);q.y+=m.y*(5.*head+11.*front);
 float a=m.z*head,s=sin(a),k=cos(a);vec2 o=vec2(515.,890.),d=q-o;q=o+vec2(d.x*k-d.y*s,d.x*s+d.y*k);
 float lock=smoothstep(620.,1450.,p.y)*bell(p.x-215.,115.);
 float back=smoothstep(520.,960.,p.y)*(1.-smoothstep(960.,1130.,p.y))*bell(p.x-815.,75.);
 q.x+=h.x*13.*lock+h.y*8.*back;
 q.y-=m.w*4.*(1.-smoothstep(1120.,1536.,p.y));
 q.x+=68.;gl_Position=vec4(q.x/580.-1.,1.-q.y/768.,0.,1.);}`;
  const FS = `precision mediump float;varying vec2 uv;uniform sampler2D x;void main(){gl_FragColor=texture2D(x,uv);}`;
  const prog = gl.createProgram();
  for (const [kind, text] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) {
    const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(prog, s);
  }
  gl.linkProgram(prog); gl.useProgram(prog);
  const GX = 80, GY = 120, pts = [], idx = [];
  for (let j = 0; j <= GY; j++) for (let i = 0; i <= GX; i++) pts.push(i * 1024 / GX, j * 1536 / GY);
  for (let j = 0; j < GY; j++) for (let i = 0; i < GX; i++) { const a = j * (GX + 1) + i, b = a + GX + 1; idx.push(a, b, a + 1, a + 1, b, b + 1); }
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(pts), gl.STATIC_DRAW);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(idx), gl.STATIC_DRAW);
  const P = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(P); gl.vertexAttribPointer(P, 2, gl.FLOAT, false, 0, 0);
  const uM = gl.getUniformLocation(prog, 'm'), uH = gl.getUniformLocation(prog, 'h');
  const face = document.createElement('canvas'); face.width = face.height = N; const g = face.getContext('2d');
  let painted = '';
  function paintFace() {
    const key = Object.values(level).map(x => x.toFixed(2)).join(); if (key === painted) return; painted = key;
    g.globalAlpha = 1; g.clearRect(0, 0, N, N); g.drawImage(pic.base, OX, OY, N, N, 0, 0, N, N);
    for (const k in level) if (level[k] > 0) { g.globalAlpha = level[k]; g.drawImage(pic[k], OX, OY, N, N, 0, 0, N, N); }
    gl.texSubImage2D(gl.TEXTURE_2D, 0, OX, OY, gl.RGBA, gl.UNSIGNED_BYTE, face);
  }

  // ---- movement: her eyes are on the table, she turns to the viewers when she speaks
  const pose = { yaw: 0, pitch: 0, roll: 0 }, hair = [0, 0], speed = [0, 0];
  let blinkAt = 1200, before = 0, talk = 0, frames = 0;
  const go = (k, to, dt, ms) => { const d = dt / ms; level[k] += Math.max(-d, Math.min(d, to - level[k])); };
  function draw(now) {
    if (now - before < 26) return requestAnimationFrame(draw);  // the video has 30 frames a second, more only takes them from it
    const dt = Math.min(50, now - before), s = now / 1000; before = now; frames++;
    const mouth = mouthNow(); talk += ((speech ? 1 : 0) - talk) * Math.min(1, dt / 350);
    for (const k in level) if (k !== 'eyes_closed') go(k, mouth === k ? 1 : 0, dt, mouth === k ? 45 : 70);
    if (now > blinkAt + 130) blinkAt = now + 2200 + Math.random() * 3800;
    go('eyes_closed', now >= blinkAt && now <= blinkAt + 130 ? 1 : 0, dt, 55);
    const to = {
      yaw: (1 - talk) * (-.6 + .3 * Math.sin(s * .31)) + talk * .3 * Math.sin(s * .9),
      pitch: (1 - talk) * (-.15 + .3 * Math.sin(s * .23 + 2)) + talk * .35 * Math.sin(s * 4.7),
      roll: .012 * Math.sin(s * .37) + talk * .01 * Math.sin(s * 2.1)
    };
    const was = pose.yaw, e = 1 - Math.exp(-dt / 260); for (const k in pose) pose[k] += (to[k] - pose[k]) * e;
    const push = dt ? (pose.yaw - was) / dt * 1000 : 0;
    for (let i = 0; i < 2; i++) {
      const goal = .35 * Math.sin(s * (i ? 1.1 : .8) + i) - push * .8;
      speed[i] += ((goal - hair[i]) * (i ? 30 : 18) - speed[i] * 4) * dt / 1000; hair[i] += speed[i] * dt / 1000;
    }
    paintFace(); gl.viewport(0, 0, c.width, c.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.uniform4f(uM, pose.yaw, pose.pitch, pose.roll, .5 + .5 * Math.sin(s * 1.5)); gl.uniform2f(uH, hair[0], hair[1]);
    gl.drawElements(gl.TRIANGLES, idx.length, gl.UNSIGNED_SHORT, 0); requestAnimationFrame(draw);
  }
  const ready = Promise.all(Object.entries(ART).map(([k, u]) => { const i = new Image(); i.src = u; pic[k] = i; return i.decode(); })).then(() => {
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, pic.base);
    for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    requestAnimationFrame(draw);
  });
  window.vanessa = {
    ready, state: () => ({ frames, level: { ...level }, speaking: !!speech, sound: audio && audio.state }),
    // answers when the phrase begins; the next one waits for its end
    say: (b64, text, ends) => { const p = last.then(() => play(b64, text, ends)); last = p.then(x => x.done).catch(() => {}); return p.then(x => x.length); }
  };
})();
