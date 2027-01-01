// Draws her from layers. One bend is shared by all of them: the body carries the head, so nothing slides apart.
// The head itself is never bent: it moves, leans and turns as one hard piece (`hard`), only the neck and the hair give way.
const W = 1800, H = 1812, LEFT = 400, PIVOT = 1900;   // the figure stands at the right, the hands need room at the left; she leans about PIVOT
const box = document.createElement('div');
box.id = 'vanessa'; box.setAttribute('aria-hidden', 'true');
box.style.cssText = `position:fixed;right:-4.5vh;bottom:0;height:66vh;aspect-ratio:${W}/${H};pointer-events:none;z-index:2147483000`;
const canvas = document.createElement('canvas'); canvas.width = W * .75; canvas.height = H * .75;
canvas.style.cssText = 'width:100%;height:100%;display:block'; box.append(canvas);
const put = () => { if (document.documentElement && !box.isConnected) document.documentElement.append(box); };
put(); document.addEventListener('DOMContentLoaded', put); setInterval(put, 1000);

const gl = canvas.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: true });
const VS = `precision highp float;attribute vec2 p,spot;
uniform vec4 at,body,head,face;uniform vec3 hair;uniform float sink;uniform vec2 lift;uniform vec2 slip;uniform vec4 hand;uniform int kind;
varying vec2 uv,place;
vec2 turned(vec2 q,vec2 o,float a){vec2 d=q-o;float s=sin(a),k=cos(a);return o+vec2(d.x*k-d.y*s,d.x*s+d.y*k);}
float eye(vec2 q,vec2 o){float x=(q.x-o.x)/62.;float low=(1.-x*x)*(1.-smoothstep(.75,1.,abs(x)));
 return max(low,0.)*smoothstep(o.y-66.,o.y-8.,q.y)*(1.-smoothstep(o.y-8.,o.y+42.,q.y));}
void main(){
 uv=p;vec2 q=kind==9?spot:at.xy+p*at.zw;place=q;
 if(kind==3)q.y+=face.x*50.*(eye(q,vec2(411.,526.))+eye(q,vec2(610.,526.)));             // lids
 if(kind==4){float x=(q.x-512.)/62.;q.y-=face.y*18.*(x*x-.22);q.x+=face.y*7.*x;}          // corners of the lips
 if(kind==5){float s=q.x<512.?1.:-1.;q.y-=face.z*(s>0.?4.:13.);q.y+=face.w*s*(q.x-(512.-s*105.))*.16;}
 q+=slip;
 if(kind==8)q=turned(q,at.xy+hand.xy*at.zw,hand.z);                                      // the end of the sleeve
 if(kind<8){                                                                               // the sleeves (8, 9) are hung on the body in arms.js
 bool hard=kind==3||kind==4||kind==5||kind==7;float soft=hard?0.:kind==6?1.:smoothstep(740.,1080.,q.y),up=1.-soft; // soft: how far it goes with the chest
 if(kind==1||kind==2)up=1.-(kind==1?.5:.6)*smoothstep(660.,1450.,q.y);                    // hair: 1 before the coat, 2 behind it
 q+=vec2(head.x*(hard?15.:9.),head.y*(hard?12.:6.))*up;
 q=mix(q,turned(q,vec2(515.,930.),head.z),up);q.y+=head.w*up;                               // head.w: the head hangs down in front of the chest
 if(kind==1)q.x+=hair.x*30.*smoothstep(640.,1450.,place.y);
 if(kind==2)q.x+=hair.y*20.*smoothstep(640.,1300.,place.y);
 float u=clamp((q.x-515.)/470.,-1.,1.),low=hard?1.:1.-smoothstep(1100.,1700.,q.y);
 q.x+=body.y*(50.-34.*u*u*soft);                                                          // the chest turns, its middle goes the furthest
 q.y+=body.y*16.*u*low*soft;
 q.y-=body.z*(16.+34.*smoothstep(.2,.75,abs(u))*soft)*low;                                     // shoulders
 q.y-=(lift.x*smoothstep(.15,.7,-u)+lift.y*smoothstep(.15,.7,u))*30.*low*soft;                 // the shoulder of a raised arm
 q.y-=body.w*5.*low;
 q.y+=sink;
 q=turned(q,vec2(515.,${PIVOT}.),body.x);q.y+=14.;}
 gl_Position=vec4((q.x+${LEFT}.)/${W / 2}.-1.,1.-q.y/${H / 2}.,0.,1.);}`;
const FS = `precision highp float;varying vec2 uv,place;uniform sampler2D x,white;uniform vec4 eyes;uniform vec2 slip;
uniform float show,blush;uniform bool inEye;
void main(){vec4 c=texture2D(x,uv)*show;
 if(inEye){vec2 w=(place+slip-eyes.xy)/eyes.zw;c*=texture2D(white,w).a;}
 if(blush>0.){vec2 a=(place-vec2(400.,640.))/vec2(82.,44.),b=(place-vec2(624.,640.))/vec2(82.,44.);
  float k=blush*.5*(exp(-dot(a,a))+exp(-dot(b,b)));c.rgb=mix(c.rgb,vec3(.93,.32,.30)*c.a,k);}
 gl_FragColor=c;}`;
const prog = gl.createProgram();
for (const [kind, text] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) {
  const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
  gl.attachShader(prog, s);
}
gl.linkProgram(prog);
if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
gl.useProgram(prog);
const GRID = 48, pts = [], idx = [];
for (let j = 0; j <= GRID; j++) for (let i = 0; i <= GRID; i++) pts.push(i / GRID, j / GRID);
for (let j = 0; j < GRID; j++) for (let i = 0; i < GRID; i++) { const a = j * (GRID + 1) + i, b = a + GRID + 1; idx.push(a, b, a + 1, a + 1, b, b + 1); }
const [grid, gridIdx, bandXY, bandUV, bandIdx] = Array.from({ length: 5 }, () => gl.createBuffer());
gl.bindBuffer(gl.ARRAY_BUFFER, grid); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(pts), gl.STATIC_DRAW);
gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gridIdx); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(idx), gl.STATIC_DRAW);
const P = gl.getAttribLocation(prog, 'p'), SPOT = gl.getAttribLocation(prog, 'spot'); gl.enableVertexAttribArray(P); gl.enableVertexAttribArray(SPOT);
function points(uv, xy, idx) { for (const [a, b] of [[P, uv], [SPOT, xy]]) { gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0); } gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, idx); }
points(grid, grid, gridIdx);
const U = Object.fromEntries(['at', 'body', 'head', 'face', 'hair', 'slip', 'hand', 'kind', 'x', 'white', 'eyes', 'show', 'blush', 'inEye', 'sink', 'lift'].map(n => [n, gl.getUniformLocation(prog, n)]));
gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

const tex = {};
async function load(name, uri) {
  const i = new Image(); i.src = uri; await i.decode();
  gl.bindTexture(gl.TEXTURE_2D, tex[name] = gl.createTexture()); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, i);
  for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
}
const KIND = { neck: 0, front_hair: 1, back_hair: 2, eyelash: 3, mouth: 4, eyebrow: 5, coat: 6, collar_back: 6 };
function begin(m) {
  gl.viewport(0, 0, canvas.width, canvas.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
  gl.uniform4f(U.body, m.lean, m.turn, m.shrug, m.breath); gl.uniform4f(U.head, m.yaw, m.pitch, m.roll, m.drop);
  gl.uniform4f(U.face, m.lid, m.smile, m.brow, m.frown); gl.uniform3f(U.hair, m.hair[0], m.hair[1], 0); gl.uniform1f(U.sink, m.sink + m.give); gl.uniform2f(U.lift, m.liftL, m.liftR);
}
function layer(name, at, o = {}) {
  const show = o.show ?? 1; if (show <= .003) return;
  gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex[name]); gl.uniform1i(U.x, 0);
  gl.uniform4fv(U.at, at); gl.uniform2fv(U.slip, o.slip || [0, 0]); gl.uniform4fv(U.hand, o.hand || [0, 0, 0, 0]);
  gl.uniform1i(U.kind, o.kind ?? KIND[name] ?? 7); gl.uniform1f(U.show, show); gl.uniform1f(U.blush, o.blush || 0); gl.uniform1i(U.inEye, o.inEye ? 1 : 0);
  if (o.inEye) { gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, tex.eyewhite); gl.uniform1i(U.white, 1); gl.uniform4fv(U.eyes, o.inEye); }
  gl.drawElements(gl.TRIANGLES, idx.length, gl.UNSIGNED_SHORT, 0);
}
// a strip of cloth, `wide` points in a row: its rows from..to
function strip(name, xy, uv, wide, from, to) {
  const idx = []; for (let j = from; j < to; j++) for (let i = 0; i < wide - 1; i++) { const a = j * wide + i, b = a + wide; idx.push(a, b, a + 1, a + 1, b, b + 1); }
  for (const [b, v] of [[bandXY, xy], [bandUV, uv]]) { gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(v), gl.DYNAMIC_DRAW); }
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, bandIdx); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(idx), gl.DYNAMIC_DRAW); points(bandUV, bandXY, bandIdx);
  gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex[name]); gl.uniform1i(U.x, 0); gl.uniform4f(U.at, 0, 0, 1, 1); gl.uniform1i(U.kind, 9); gl.uniform1f(U.show, 1); gl.uniform1f(U.blush, 0); gl.uniform1i(U.inEye, 0);
  gl.drawElements(gl.TRIANGLES, idx.length, gl.UNSIGNED_SHORT, 0); points(grid, grid, gridIdx);
}
