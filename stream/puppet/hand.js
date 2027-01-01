// Her hand is a body with bones, drawn as the rest of her is painted: a warm even skin and a brown line around it.
// It bends every finger and turns about the wrist, so one hand does all the gestures and nothing is ever swapped.
// Measures are units of the drawing, taken from the painted hand: the wrist is the origin, the fingers go up (y),
// the palm looks at the viewer (z), the thumb is at the right (x). The other hand is its mirror.
const KNUCKLE = [[49, 171, -6], [7, 174, -8], [-33, 164, -6], [-73, 146, 0]];              // index, middle, ring, little
const LONG = [[100, 63, 45], [112, 72, 47], [102, 66, 45], [76, 46, 37]], THICK = [[23, 20, 18.5, 16], [23.5, 20.5, 19, 16.5], [22.5, 19.5, 18, 15.5], [19, 16.5, 15, 13]];
const PALM = [[[24, 20, -4, 36], [49, 171, -6, 24]], [[8, 20, -6, 38], [7, 174, -8, 25]], [[-10, 20, -5, 38], [-33, 164, -6, 24]], [[-24, 22, -2, 36], [-73, 146, 0, 21]], [[-34, 35, 12, 32], [-62, 110, 8, 24]]];
const THUMB = { from: [34, 32, 12], long: [107, 78, 42], thick: [35, 26, 22, 16.5] };
const BONES = 26, FINGERS = 5, WEB = [.6, .58, .6, .6];                                // the last four bones: the skin between the fingers, so far along them

// p: fingers [spread, bend of the first joint, of the second] x4, thumb [away, to the palm] x3, twist about the forearm, tilt to the viewer
// place: x, y - the wrist, a - the lean of the hand, from - where the forearm comes out of the cuff, side: -1 the left of the picture
function skeleton(p, place) {
  const ct = Math.cos(p.twist), st = Math.sin(p.twist), ci = Math.cos(p.tilt), si = Math.sin(p.tilt), ca = Math.cos(place.a), sa = Math.sin(place.a), m = -place.side;
  const turn = ([x, y, z]) => {
    const x1 = x * ct + z * st, z1 = z * ct - x * st, y2 = y * ci - z1 * si, z2 = y * si + z1 * ci;
    return [(x1 * ca + y2 * sa) * m, -(y2 * ca - x1 * sa), z2];
  };
  const at = v => { const q = turn(v); return [place.x + q[0], place.y + q[1], q[2] + (place.z || 0)]; };
  const A = [], B = [], nails = [], balls = [], bone = (a, ra, b, rb) => { A.push(...at(a), ra); B.push(...at(b), rb); };
  A.push(...place.from, 0, 56); B.push(...at([0, 6, 0]), 53);
  for (const [a, b] of PALM) bone(a, a[3], b, b[3]);
  const [ta, tb, tc, td, te, tf] = p.thumb, way = (u, v) => [Math.sin(u) * Math.cos(v), Math.cos(u) * Math.cos(v), Math.sin(v)];
  const go = (a, d, l) => a.map((x, i) => x + d[i] * l), chains = [];
  const t1 = go(THUMB.from, way(ta, tb), THUMB.long[0]), t2 = go(t1, way(tc, td), THUMB.long[1]), t3 = go(t2, way(te, tf), THUMB.long[2]);
  bone(THUMB.from, THUMB.thick[0], t1, THUMB.thick[1]);
  for (let i = 0; i < 4; i++) {
    const [spread, f1, f2] = p.fingers[i], f3 = f1 + f2 * 1.62, dir = f => [Math.sin(spread) * Math.cos(f), Math.cos(spread) * Math.cos(f), Math.sin(f)], r = THICK[i];
    const k0 = KNUCKLE[i], k1 = go(k0, dir(f1), LONG[i][0]), k2 = go(k1, dir(f1 + f2), LONG[i][1]), k3 = go(k2, dir(f3), LONG[i][2]);
    bone(k0, r[0], k1, r[1]); bone(k1, r[1], k2, r[2]); bone(k2, r[2], k3, r[3]); chains.push([k0, k3, dir(f3 - Math.PI / 2), k1]);
  }
  const r = THUMB.thick, e = way(te, tf);
  bone(t1, r[1], t2, r[2]); bone(t2, r[2], t3, r[3]); bone(t3, r[3], t3, r[3]);
  const along = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k), folds = chains.map((c, i) => along(c[0], c[3], WEB[i]));
  for (let i = 0; i < 3; i++) bone(folds[i], 12, folds[i + 1], 12);
  bone(along(THUMB.from, t1, .94), 15, along(PALM[0][0], PALM[0][1], .86), 15);
  // the nail of the thumb looks away from the palm and to the side
  const side = [.45, .1, -.9], dot = side[0] * e[0] + side[1] * e[1] + side[2] * e[2]; chains.push([t1, t3, side.map((v, i) => v - dot * e[i])]);
  for (const [a, b, n] of chains) {
    const u = at(a), v = at(b), nn = turn(n), len = Math.hypot(...nn) || 1; nails.push(...nn.map(x => x / len));
    balls.push((u[0] + v[0]) / 2, (u[1] + v[1]) / 2, (u[2] + v[2]) / 2, 0);
  }
  for (let i = 0; i < FINGERS; i++) for (let k = 0; k < 3; k++) for (const E of [A, B]) {     // a ball around every finger: far from it nothing is counted
    const n = (7 + i * 3 + k) * 4, d = Math.hypot(E[n] - balls[i * 4], E[n + 1] - balls[i * 4 + 1], E[n + 2] - balls[i * 4 + 2]) + E[n + 3]; balls[i * 4 + 3] = Math.max(balls[i * 4 + 3], d);
  }
  return { A, B, nails, balls };
}

const HAND_VS = `#version 300 es
in vec2 p;uniform vec4 box;out vec2 q;
void main(){q=box.xy+p*box.zw;gl_Position=vec4((q.x+${LEFT}.)/${W / 2}.-1.,1.-q.y/${H / 2}.,0.,1.);}`;
const HAND_FS = n => `#version 300 es
precision highp float;
#define HANDS ${n}
in vec2 q;out vec4 color;
uniform vec4 a[${BONES * n}],b[${BONES * n}],ball[${FINGERS * n}];uniform vec3 nail[${FINGERS * n}];uniform vec2 deep;uniform float touch;
float cone(vec3 p,vec4 a,vec4 b){                                                          // a bone with its flesh: two balls and what lies between
 vec3 ba=b.xyz-a.xyz,pa=p-a.xyz;float l2=dot(ba,ba);if(l2<1.)return length(pa)-a.w;
 float rr=a.w-b.w,a2=l2-rr*rr,il=1./l2,y=dot(pa,ba),z=y-l2;vec3 t=pa*l2-ba*y;float x2=dot(t,t),y2=y*y*l2,z2=z*z*l2,k=sign(rr)*rr*rr*x2;
 if(sign(z)*a2*z2>k)return sqrt(x2+z2)*il-b.w;
 if(sign(y)*a2*y2<k)return sqrt(x2+y2)*il-a.w;
 return(sqrt(x2*a2*il)+y*rr)*il-a.w;}
float melt(float a,float b,float k){float h=max(k-abs(a-b),0.)/k;return min(a,b)-h*h*k*.25;}
float one,two;int id;                                                                  // the nearest finger and the next one, without the palm
float map(vec3 p){
 float all=1e5;one=two=1e5;id=0;
 for(int h=0;h<HANDS;h++){
  int o=h*${BONES};float palm=cone(p,a[o],b[o]);for(int i=1;i<7;i++)palm=melt(palm,cone(p,a[o+i],b[o+i]),30.);
  float skin=1e5;for(int i=22;i<${BONES};i++)skin=min(skin,cone(p,a[o+i],b[o+i]));palm=melt(palm,skin,26.);
  float hand=palm;
  for(int f=0;f<${FINGERS};f++){
   int k=o+7+f*3;vec4 c=ball[h*${FINGERS}+f];if(length(p-c.xyz)-c.w<hand+20.){
   float first=cone(p,a[k],b[k]),rest=melt(cone(p,a[k+1],b[k+1]),cone(p,a[k+2],b[k+2]),5.);
   float own=min(first,rest);if(own<one){two=one;one=own;id=h*${FINGERS}+f;}else two=min(two,own);hand=min(hand,melt(melt(palm,first,f==4?22.:20.),rest,5.));}
  }
  all=min(all,hand);
 }
 return all;}
void main(){
 const float ink=4.2;vec3 p=vec3(q,deep.x);float d=1e5,last=1e5,least=1e5,line=0.;bool hit=false;
 for(int i=0;i<90;i++){
  d=map(p);least=min(least,d);if(d<.3){hit=true;break;}
  if(d>last)line=max(line,1.-smoothstep(ink-1.3,ink+.4,last));                             // the ray went by an edge: there is a line around it
  last=d;p.z-=max(d*.96,.3);if(p.z<deep.y)break;
 }
 vec3 brown=vec3(.45,.18,.10);
 if(!hit){float w=1.-smoothstep(ink-1.3,ink+.4,least);float s=touch*.5*pow(1.-smoothstep(0.,34.,least),2.)*(1.-w);color=vec4(brown*w+vec3(.10,.02,.015)*s,w+s);return;}
 float mine=one,next=two;int who=id;
 vec3 n=vec3(0.);float open=0.;                                                           // one loop for all the samples: the shader is built much faster
 for(int i=0;i<6;i++){
  if(i==4)n=normalize(n);
  vec3 e=i<4?vec3(((i+3)>>1&1)*2-1,(i>>1&1)*2-1,(i&1)*2-1)*.8:n*(i==4?16.:34.);float v=map(p+e);
  if(i<4)n+=e*v;else open+=clamp(v/(i==4?16.:34.),0.,1.)*(i==4?.55:.45);
 }
 if(mine<7.&&next<14.){                                                                    // two fingers side by side: a line, but not lower than the skin between them
  int h=who/${FINGERS},f=who-h*${FINGERS},k=h*${BONES}+7+f*3;vec3 u=b[k].xyz-a[k].xyz;
  line=max(line,(1.-smoothstep(ink*.55,ink*.55+2.2,abs(next-mine)))*(f==4?1.:smoothstep(.45,.65,dot(p-a[k].xyz,u)/dot(u,u))));}
 vec3 sun=normalize(vec3(-.42,-.62,.66));float lit=dot(n,sun),s=smoothstep(-.35,.55,lit)*mix(.35,1.,open);
 vec3 skin=mix(vec3(.82,.50,.37),vec3(.968,.785,.675),smoothstep(0.,.85,s));
 skin=mix(skin,vec3(.985,.865,.785),smoothstep(.86,.97,lit)*.75*open);
 skin=mix(skin,vec3(.89,.60,.47),pow(1.-clamp(n.z,0.,1.),3.)*.55);
 {int h=who/${FINGERS},f=who-h*${FINGERS},k=h*${BONES}+7+f*3+(f==4?1:2);vec3 u=b[k].xyz-a[k].xyz;float l=length(u);u/=l;vec3 v=p-b[k].xyz,m=nail[who],c=cross(u,m);float r=b[k].w;
  vec2 g=vec2(dot(v,c)/(r*.66),(dot(v,u)-r*.12)/(r*.86));float in_=max(abs(g.x),0.)*max(abs(g.x),0.)+pow(abs(g.y),3.);
  if(mine<4.&&dot(n,m)>.25){skin=mix(skin,vec3(.99,.85,.80),1.-smoothstep(.8,1.,in_));skin=mix(skin,vec3(.76,.42,.30),(1.-smoothstep(.10,.26,abs(in_-1.)))*.75);}}
 color=vec4(mix(skin,brown,line),1.);}`;
const SKIN = {};
function skinProgram(n) {
  const g = gl.createProgram();
  for (const [kind, text] of [[gl.VERTEX_SHADER, HAND_VS], [gl.FRAGMENT_SHADER, HAND_FS(n)]]) {
    const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); gl.attachShader(g, s);
  }
  gl.bindAttribLocation(g, P, 'p'); gl.linkProgram(g); if (!gl.getProgramParameter(g, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(g));
  return { g, at: Object.fromEntries(['a', 'b', 'ball', 'nail', 'deep', 'box', 'touch'].map(k => [k, gl.getUniformLocation(g, k)])) };
}
// one hand, or two that touch each other
function drawHands(hands, touch = 0) {
  const n = hands.length, { g, at } = SKIN[n] || (SKIN[n] = skinProgram(n)), all = k => hands.flatMap(h => h[k]), A = all('A'), B = all('B'), low = [1e5, 1e5, 1e5], high = [-1e5, -1e5, -1e5];
  for (const E of [A, B]) for (let i = 0; i < E.length; i += 4) for (let k = 0; k < 3; k++) { low[k] = Math.min(low[k], E[i + k] - E[i + 3] - 8 - 30 * touch); high[k] = Math.max(high[k], E[i + k] + E[i + 3] + 8 + 30 * touch); }
  gl.useProgram(g); gl.uniform4fv(at.a, A); gl.uniform4fv(at.b, B); gl.uniform4fv(at.ball, all('balls')); gl.uniform3fv(at.nail, all('nails'));
  gl.uniform1f(at.touch, touch); gl.uniform2f(at.deep, high[2], low[2]); gl.uniform4f(at.box, low[0], low[1], high[0] - low[0], high[1] - low[1]);
  gl.drawElements(gl.TRIANGLES, idx.length, gl.UNSIGNED_SHORT, 0); gl.useProgram(prog);
}
