// The brain that can be turned and touched. The map of the docs and the mini app both
// draw it with this file; what they say about the regions is their own.
//
// brainView({host, tags, lines, brain, name, pick}) -> {show}
//   host   the box it is drawn in, `tags` and `lines` (an svg) lie in it over the picture
//   brain  the meshes of mesh.js, name(id) the word for a region, pick(id) one was touched
// show({sel, inner, path, live, busy})
//   sel    the region chosen, inner: see through the cortex
//   path   regions a signal has gone through, the last one is where it is now
//   live   region: how bright, 1 is the usual; busy: regions that breathe
(function () {
"use strict";
const COLOR={prefrontal:0x4f6dff,motor:0x9b4dff,cortex:0x6a5a9e,broca:0xff4fae,temporal:0x14a98c,occipital:0xe8742c,other:0x49447a,cingulate:0xc22d6e,cerebellum:0x2b6fa8,stem:0x8d97c4,spinal:0x8d97c4,basal:0xd143e0,thalamus:0xffb31f,hypothalamus:0xff7a7a,reward:0xc8f032,amygdala:0xff3b2f,hippocampus:0x7d6bff};
const DEEP=['cingulate','basal','thalamus','hypothalamus','reward','amygdala','hippocampus'];
const BELOW=['cerebellum','stem','spinal'];
const OUTER=['prefrontal','motor','cortex','broca','temporal','occipital',...BELOW];
const CHOSEN=0x22e6ff,SIGNAL=0xff3bd4;
const hue=id=>'#'+COLOR[id].toString(16).padStart(6,'0');

// Scan lines and a glowing edge over the plain shading; `glass` makes a region clear.
const PAINT=`
  float rim=pow(1.-abs(dot(normalize(vViewPosition),normal)),2.4);
  float slice=smoothstep(.72,1.,abs(fract(vP.y/4.5)-.5)*2.);
  float band=exp(-pow((vP.y-sweep)/4.,2.));
  vec3 glow=mix(tint,vec3(.34,.46,1.),glass*.8);
  gl_FragColor.rgb=gl_FragColor.rgb*(.5-.1*slice+.25*hot)*live+glow*(1.45*rim+.34*slice+.1*hot)*min(live,1.)+tint*max(0.,live-1.)*(.5+.5*rim)+vec3(.13,.9,1.)*band*.6;
  gl_FragColor.a*=mix(1.,.12+3.2*rim+1.1*slice+3.*band,glass);`;

function brainView({host,tags,lines,brain:B,name,pick}){
  const T=THREE,gl=new T.WebGLRenderer({antialias:true,alpha:true});
  const calm=matchMedia('(prefers-reduced-motion:reduce)').matches;
  let sel='prefrontal',inner=false,walk=[],live={},busy=[];
  gl.setPixelRatio(Math.min(devicePixelRatio,2));gl.outputEncoding=T.sRGBEncoding;host.prepend(gl.domElement);
  const scene=new T.Scene(),cam=new T.PerspectiveCamera(26,1,10,2000),head=new T.Group(),mats={};
  const sweep={value:-999};
  scene.add(head,new T.HemisphereLight(0xcfd4ff,0x1c0a33,.6));
  const key=new T.DirectionalLight(0xe8ecff,.85),rim=new T.DirectionalLight(SIGNAL,1.3),low=new T.DirectionalLight(CHOSEN,.55);
  key.position.set(-120,190,220);rim.position.set(170,110,-220);low.position.set(60,-160,120);scene.add(key,rim,low);
  const bytes=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)),mid=[0,-15,-8];
  const to=(x,y,z)=>new T.Vector3(-(y-mid[1]),z-mid[2],-(x-mid[0]));
  const lin=h=>new T.Color(h).convertSRGBToLinear();

  // ---------------------------------------------------------------- the regions
  function mat(id){
    if(mats[id])return mats[id];
    const m=new T.MeshStandardMaterial({color:lin(COLOR[id]),roughness:.42,metalness:.1,vertexColors:true,side:T.DoubleSide});
    const u=m.userData={id,base:lin(COLOR[id]),glass:{value:0},hot:{value:0},live:{value:1},tint:{value:new T.Color(COLOR[id])},a:1,l:1};
    m.onBeforeCompile=s=>{
      Object.assign(s.uniforms,{glass:u.glass,hot:u.hot,live:u.live,tint:u.tint,sweep});
      s.vertexShader='varying vec3 vP;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nvP=position;');
      s.fragmentShader='uniform float glass,hot,live,sweep;uniform vec3 tint;varying vec3 vP;\n'+s.fragmentShader.replace('#include <dithering_fragment>',PAINT);
    };
    return mats[id]=m;
  }
  const meshes=B.meshes.map(m=>{
    const q=new Uint16Array(bytes(m.v).buffer),s=bytes(m.s),n=q.length/3,p=new Float32Array(n*3),c=new Float32Array(n*3),g=new T.BufferGeometry();
    for(let i=0;i<n;i++){
      const k=B.scale/65535,v=to(B.lo[0]+q[i*3]*k,B.lo[1]+q[i*3+1]*k,B.lo[2]+q[i*3+2]*k);
      p.set([v.x,v.y,v.z],i*3);const d=.1+.9*Math.pow(s[i]/255,.9);c.set([d,d*.9+.1*d*d,d*.92+.08*d*d],i*3);
    }
    g.setAttribute('position',new T.BufferAttribute(p,3));g.setAttribute('color',new T.BufferAttribute(c,3));g.setIndex(new T.BufferAttribute(new Uint16Array(bytes(m.i).buffer),1));
    m.groups.forEach((x,i)=>g.addGroup(x[1],x[2],i));g.computeVertexNormals();
    const o=new T.Mesh(g,m.groups.map(x=>mat(x[0])));o.renderOrder=m.name==='deep'?0:1;head.add(o);return o;
  });
  const at={};for(const k in B.anchors)at[k]=to(...B.anchors[k]);

  // ---------------------------------------------------------------- the way of a signal
  const path=new T.Group();head.add(path);
  const flat=(h,o)=>new T.MeshBasicMaterial({color:lin(h),depthTest:false,transparent:true,...o});
  const sig=flat(SIGNAL),halo=flat(SIGNAL,{opacity:.22,blending:T.AdditiveBlending,depthWrite:false}),ink=flat(0x070612),white=flat(0xffffff);
  const dot=document.createElement('canvas');dot.width=dot.height=64;
  const d2=dot.getContext('2d'),gr=d2.createRadialGradient(32,32,0,32,32,32);
  gr.addColorStop(0,'rgba(255,255,255,1)');gr.addColorStop(.25,'rgba(255,90,220,.75)');gr.addColorStop(1,'rgba(255,40,200,0)');d2.fillStyle=gr;d2.fillRect(0,0,64,64);
  const spot=new T.SpriteMaterial({map:new T.CanvasTexture(dot),depthTest:false,depthWrite:false,transparent:true,blending:T.AdditiveBlending});
  let yaw=.06,pitch=.1,t0=0,s0=0,shown='',from=null,W=1,H=1,asked=false,pulse=null;
  const ball=(r,m,at,order)=>{const o=new T.Mesh(new T.SphereGeometry(r,16,12),m);o.position.copy(at);o.renderOrder=order;path.add(o);return o};
  const shine=(size,at)=>{const o=new T.Sprite(spot);o.scale.setScalar(size);o.position.copy(at);o.renderOrder=6;path.add(o);return o};
  function trail(){
    path.children.slice().forEach(o=>{path.remove(o);if(!o.isSprite)o.geometry.dispose()});pulse=null;
    const p=walk.map(id=>at[id]);
    if(!p.length)return;
    let last=null;
    for(let i=1;i<p.length;i++){
      const a=p[i-1],b=p[i],m=a.clone().add(b).multiplyScalar(.5),l=a.distanceTo(b);m.z+=l*.28;m.y+=l*.1;
      const curve=new T.QuadraticBezierCurve3(a,m,b),now=i===p.length-1;
      const tubes=[[now?1.1:.55,sig],[now?3.2:1.7,halo]].map(([r,mm])=>{const o=new T.Mesh(new T.TubeGeometry(curve,30,r,8),mm);o.renderOrder=5;path.add(o);return o});
      if(now)last={curve,tubes};
    }
    p.forEach((a,i)=>{const big=i===p.length-1;ball(big?4:2.4,sig,a,6);ball(big?2.1:1.1,ink,a,7)});
    const end=shine(24,p[p.length-1]);
    if(last&&!calm)pulse={...last,end,head:ball(2.3,white,p[p.length-2],9),glow:shine(20,p[p.length-2])};
  }
  function runPulse(now){
    const t=(now-s0)/850,{curve,tubes,head:h,glow,end}=pulse,k=t%1,at=curve.getPoint(Math.min(1,k));
    h.position.copy(at);glow.position.copy(at);
    tubes.forEach(o=>o.geometry.setDrawRange(0,t<1?Math.ceil(k*30)*48:Infinity));
    end.scale.setScalar(t<1?0:24+26*Math.max(0,1-k*3));
    if(t>=2){h.visible=glow.visible=false;end.scale.setScalar(24);pulse=null}
  }

  // ---------------------------------------------------------------- drawing
  function want(u){
    const on=u.id===sel,cortex=!BELOW.includes(u.id)&&(!DEEP.includes(u.id)||u.id==='cingulate');
    const ghost=inner&&!on&&(cortex||u.id==='cerebellum');
    return{a:ghost?.2:1,g:ghost?1:0,h:on?1:0,l:live[u.id]??1,c:on?lin(CHOSEN):u.base};
  }
  function change(now){
    const k=calm?1:Math.min(1,Math.max(0,(now-t0)/420)),e=k*k*(3-2*k);
    from.forEach(({m,a,g,h,l,c,w})=>{
      const u=m.userData;
      u.a=a+(w.a-a)*e;u.l=l+(w.l-l)*e;u.glass.value=g+(w.g-g)*e;u.hot.value=h+(w.h-h)*e;m.color.copy(c).lerp(w.c,e);u.tint.value.copy(m.color).convertLinearToSRGB();
      const clear=u.a<.995;m.opacity=u.a;m.transparent=clear;m.depthWrite=!clear;
    });
    if(k===1)from=null;
  }
  function breathe(now){
    Object.values(mats).forEach(({userData:u})=>u.live.value=u.l*(busy.includes(u.id)?1.25+.35*Math.sin(now/450):1));
  }
  function tick(){if(!asked){asked=true;requestAnimationFrame(frame)}}
  function frame(now){
    asked=false;
    const t=(now-s0)/1100,sweeping=!calm&&t<1;sweep.value=sweeping?-100+210*Math.max(0,t):-999;
    if(pulse)runPulse(Math.max(now,s0));
    if(from)change(now);
    breathe(calm?0:now);
    head.rotation.set(pitch,yaw,0);gl.render(scene,cam);label();
    if(from||pulse||sweeping||(busy.length&&!calm&&host.isConnected))tick();
  }
  const seen=id=>{const v=at[id].clone().applyEuler(head.rotation).project(cam);return{id,x:(v.x+1)/2*W,y:(1-v.y)/2*H}};
  function label(){
    const small=W<600,set=small?[sel]:inner?[...DEEP,...BELOW,...(DEEP.includes(sel)||BELOW.includes(sel)?[]:[sel])]:OUTER;
    const pts=set.map(seen).sort((a,b)=>a.x-b.x);
    const half=Math.ceil(pts.length/2),sides=small?[[],pts]:[pts.slice(0,half),pts.slice(half)];
    let html='',drawn='';
    sides.forEach((s,side)=>{
      s.sort((a,b)=>a.y-b.y);const gap=38,ys=s.map(p=>Math.min(Math.max(p.y,20),H-20));
      for(let i=1;i<ys.length;i++)ys[i]=Math.max(ys[i],ys[i-1]+gap);
      for(let i=ys.length-1;i>=0;i--)ys[i]=Math.min(ys[i],i===ys.length-1?H-20:ys[i+1]-gap);
      s.forEach((p,i)=>{const on=p.id===sel,y=small?18:ys[i];html+=`<button data-r="${p.id}" aria-pressed="${on}" style="top:${y}px;${side?'right':'left'}:0;--h:${hue(p.id)};--stripe:${side?-4:4}px">${name(p.id)}</button>`;p.ly=y;p.side=side;p.on=on});
    });
    const key=pts.map(p=>p.id+p.side).join()+sel+small;
    if(tags.dataset.k!==key){const f=tags.contains(document.activeElement)&&document.activeElement.dataset.r;tags.innerHTML=html;tags.dataset.k=key;if(f)tags.querySelector(`[data-r=${f}]`)?.focus()}
    const box=host.getBoundingClientRect();
    pts.forEach(p=>{const b=tags.querySelector(`[data-r=${p.id}]`);b.style.top=p.ly+'px';const r=b.getBoundingClientRect(),x=p.side?r.left-box.left-3:r.right-box.left+3;drawn+=`<line class="${p.on?'on':''}" x1="${x}" y1="${p.ly}" x2="${p.x}" y2="${p.y}"/>`});
    lines.innerHTML=drawn;
  }
  function size(){
    if(!host.clientWidth)return;
    W=host.clientWidth;H=host.clientHeight;gl.setSize(W,H,false);cam.aspect=W/H;
    const room=W<600?W-16:W-220,f=Math.tan(cam.fov*Math.PI/360);
    const d=Math.max(166/(2*f),176/(2*f)*H/room);cam.position.set(0,-6,d+30);cam.lookAt(0,-6,0);cam.updateProjectionMatrix();tick();
  }

  // ---------------------------------------------------------------- hands
  let down=null;
  host.addEventListener('pointerdown',e=>{if(e.target.closest('button'))return;down={x:e.clientX,y:e.clientY,yaw,pitch,far:0};host.setPointerCapture(e.pointerId)});
  host.addEventListener('pointermove',e=>{if(!down)return;const x=e.clientX-down.x,y=e.clientY-down.y;down.far=Math.max(down.far,Math.hypot(x,y));yaw=down.yaw+x*.008;pitch=Math.max(-1.4,Math.min(1.4,down.pitch+y*.008));tick()});
  host.addEventListener('pointercancel',()=>down=null);
  host.addEventListener('pointerup',e=>{
    const d=down;down=null;if(!d||d.far>6)return;
    const b=host.getBoundingClientRect(),ray=new T.Raycaster();ray.setFromCamera({x:(e.clientX-b.left)/W*2-1,y:1-(e.clientY-b.top)/H*2},cam);
    const hits=ray.intersectObjects(meshes).map(h=>h.object.material[h.face.materialIndex].userData),h=hits.find(u=>u.a>.5)||hits[0];
    if(h&&h.id!=='other')pick(h.id);
  });
  tags.addEventListener('click',e=>{const b=e.target.closest('button');if(b)pick(b.dataset.r)});
  new ResizeObserver(size).observe(host);size();

  function show(next){
    ({sel,inner,path:walk=[],live={},busy=[]}=next);
    t0=performance.now();
    // New data about the same picture: the light changes, the signal does not run again.
    const same=[sel,inner,walk].join();
    if(same!==shown){shown=same;s0=t0;trail()}
    from=Object.values(mats).map(m=>{const u=m.userData;return{m,a:u.a,g:u.glass.value,h:u.hot.value,l:u.l,c:m.color.clone(),w:want(u)}});
    tick();
  }
  return{show};
}
// Whether the cortex has to be seen through to find this region; null: as it is.
const inside=id=>DEEP.includes(id)||(BELOW.includes(id)?null:false);
window.brainView=Object.assign(brainView,{hue,inside});
})();
