(() => {
if (window.CodeBuddyPet3D) return;

const V=(x,y,z)=>new THREE.Vector3(x,y,z), lerp=THREE.MathUtils.lerp;
const canvas=document.getElementById("pet-canvas");
if(!canvas) throw new Error("CodeBuddy pet canvas was not found.");
const renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha:true});
renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
renderer.shadowMap.enabled=true;
const scene=new THREE.Scene(), camera=new THREE.PerspectiveCamera(38,1,.1,100);
function resize(){
 const width=canvas.clientWidth,height=canvas.clientHeight;
 if(!width||!height)return;
 renderer.setSize(width,height,false);
 camera.aspect=width/height;
 camera.updateProjectionMatrix();
}
window.addEventListener("resize",resize);
if("ResizeObserver" in window)new ResizeObserver(resize).observe(canvas);
resize();
scene.add(new THREE.HemisphereLight(0xffffff,0x66708c,.85));
const sun=new THREE.DirectionalLight(0xffffff,.55);sun.position.set(4,8,6);sun.castShadow=true;
Object.assign(sun.shadow.camera,{left:-8,right:8,top:8,bottom:-8});scene.add(sun);
const floor=new THREE.Mesh(new THREE.PlaneGeometry(40,40),new THREE.ShadowMaterial({opacity:.2}));
floor.rotation.x=-Math.PI/2;floor.receiveShadow=true;scene.add(floor);

const mat=(c,o={})=>new THREE.MeshStandardMaterial(Object.assign({color:c,roughness:.6},o));
const white=mat(0xe9ebf2,{roughness:.35,metalness:.2}), dark=mat(0x2a2f3d,{metalness:.5}),
 glow=mat(0x19c6ff,{emissive:0x12b4ff,emissiveIntensity:1}), pink=mat(0xe88a92), black=mat(0x060a18,{roughness:.1});
function mesh(g,m,p,x=0,y=0,z=0,sx=1,sy=sx,sz=sx){const o=new THREE.Mesh(g,m);o.position.set(x,y,z);o.scale.set(sx,sy,sz);o.castShadow=true;p.add(o);return o}
const ball=new THREE.SphereGeometry(1,32,24);
const sph=(p,m,x,y,z,sx,sy,sz)=>mesh(ball,m,p,x,y,z,sx,sy,sz);
function group(p,x=0,y=0,z=0){const g=new THREE.Group();g.position.set(x,y,z);p.add(g);return g}

/* Fluffy fur: thousands of tiny hairs with tabby stripes */
const WHITE=new THREE.Color(0xf1f0f5),GREY=new THREE.Color(0x9a9bab),STRIPE=new THREE.Color(0x45434f);
const hair=new THREE.ConeGeometry(.022,.17,3);hair.translate(0,.06,0);
const furMat=mat(0xffffff,{roughness:.95});
function fur(p,rx,ry,rz,n,color){
 sph(p,mat(color(0,0,1).getHex(),{roughness:1}),0,0,0,rx*.97,ry*.97,rz*.97);
 const inst=new THREE.InstancedMesh(hair,furMat,n),d=new THREE.Object3D(),up=V(0,1,0);
 for(let i=0;i<n;i++){
  const y=1-2*(i+.5)/n,r=Math.sqrt(1-y*y),a=i*2.39996,u=V(Math.cos(a)*r,y,Math.sin(a)*r);
  d.position.set(u.x*rx,u.y*ry,u.z*rz);
  const normal=V(u.x/rx,u.y/ry,u.z/rz).normalize();
  d.quaternion.setFromUnitVectors(up,normal.add(V(0,-.6,-.4)).normalize());
  d.updateMatrix();inst.setMatrixAt(i,d.matrix);inst.setColorAt(i,color(u.x,u.y,u.z));
 }
 p.add(inst);
}
const root=group(scene), body=group(root), head=group(root);
fur(body,.72,.72,1.05,3500,(x,y,z)=>(y<-.2||(z>.55&&Math.abs(x)<.6))?WHITE:(Math.sin(z*11)>.6?STRIPE:GREY));

/* Head */
fur(head,1.08,.92,.9,6000,(x,y,z)=>{
 if(z>.3&&(y<.05||Math.abs(x)<.12&&y<.45))return WHITE;
 if(y>.35&&Math.sin(x*17)>.45)return STRIPE;
 if(Math.abs(x)>.7&&Math.sin(y*16)>.6)return STRIPE;
 return GREY});
const eyes=[],ears=[];
for(const s of[-1,1]){
 const e=group(head,s*.43,.06,.86);e.rotation.y=s*.25;eyes.push(e);
 sph(e,black,0,0,0,.31,.34,.13);
 sph(e,glow,0,0,.06,.25,.28,.09);
 sph(e,black,0,.01,.12,.18,.21,.06);
 sph(e,mat(0xffffff,{emissive:0xffffff}),.08,.11,.18,.065);
 sph(e,mat(0xffffff,{emissive:0xffffff}),-.08,-.08,.18,.028);
 const brow=mesh(new THREE.TorusGeometry(.2,.028,8,20,1.8),mat(0x302d38),head,s*.45,.33,.93);brow.rotation.z=.67;
 sph(head,mat(0xf7f6fa),s*.17,-.34,.85,.23,.17,.16);
 for(let i=0;i<3;i++){
  const c=new THREE.QuadraticBezierCurve3(V(s*.3,-.32-i*.05,.98),V(s*.9,-.2-i*.14,1.05),V(s*1.55,-.28-i*.24,.75));
  mesh(new THREE.TubeGeometry(c,12,.006,4),mat(0xffffff),head);
 }
 const ear=group(head,s*.68,.62,.05);ear.rotation.z=-s*.42;ears.push(ear);
 const cone=new THREE.ConeGeometry(.46,.92,24);
 mesh(cone,mat(0x8b8e9e),ear,0,.34,0,1,1,.45);
 mesh(cone,pink,ear,0,.28,.13,.68,.76,.2);
 const rim=new THREE.CatmullRomCurve3([V(-.37,0,.2),V(-.2,.4,.18),V(0,.74,.1),V(.2,.4,.18),V(.37,0,.2)]);
 mesh(new THREE.TubeGeometry(rim,30,.04,8),glow,ear);
}
sph(head,pink,0,-.21,1.02,.1,.07,.06);
const mouth=group(head,0,-.5,.84);
sph(mouth,mat(0x5a1826),0,0,0,.2,.17,.09);
sph(mouth,pink,0,-.06,.05,.14,.08,.07);

/* Collar and paw badge */
const collar=group(head,0,-.86,.02);
mesh(new THREE.TorusGeometry(.6,.11,12,48),dark,collar).rotation.x=Math.PI/2;
mesh(new THREE.TorusGeometry(.66,.028,8,48),glow,collar).rotation.x=Math.PI/2;
const badge=group(collar,0,-.12,.72);
sph(badge,dark,0,0,0,.27,.27,.1);
mesh(new THREE.TorusGeometry(.22,.022,8,32),white,badge,0,0,.08);
sph(badge,glow,0,-.05,.1,.09,.075,.03);
[[-.11,.05],[-.045,.11],[.045,.11],[.11,.05]].forEach(([x,y])=>sph(badge,glow,x,y,.1,.035,.045,.025));

/* Robotic legs */
const cyl=(a,b,h)=>new THREE.CylinderGeometry(a,b,h,20);
function paw(p){const g=group(p,0,-1.17,.1);sph(g,white,0,0,0,.29,.16,.36);
 [-.15,0,.15].forEach(x=>sph(g,white,x,-.025,.27,.09,.11,.12));return g}
const front=[],hind=[];
for(const s of[-1,1]){
 const f=group(root);f.userData.s=s;front.push(f);
 sph(f,white,s*.08,0,0,.27,.38,.34);sph(f,glow,s*.34,0,0,.04,.17,.07);
 mesh(cyl(.21,.17,.8),mat(0xd5d5df,{roughness:1}),f,0,-.45,0);
 mesh(cyl(.2,.23,.3),white,f,0,-.95,0);
 mesh(new THREE.TorusGeometry(.19,.025,8,24),glow,f,0,-.78,0).rotation.x=Math.PI/2;
 f.userData.paw=paw(f);
 const h=group(root);h.userData.s=s;hind.push(h);
 h.userData.thigh=sph(h,white,0,0,0,.34,.55,.55);
 h.userData.light=sph(h,glow,s*.32,0,.1,.05,.3,.08);
 h.userData.shin=mesh(cyl(.17,.19,1),dark,h,0,-.65,0);
 h.userData.paw=paw(h);
}

/* Tail: linked segments so it can swish */
const tail=[];let joint=group(root);
for(let i=0;i<11;i++){
 const g=group(joint,0,i?.24:0,0),r=.2+Math.sin(i/10*Math.PI)*.13;
 fur(g,r,r*1.15,r,450,()=>i>8?WHITE:(i%3==1?STRIPE:GREY));
 if(i==4){mesh(new THREE.TorusGeometry(r+.11,.07,10,28),white,g).rotation.x=Math.PI/2;sph(g,glow,0,0,r+.17,.08,.08,.05)}
 tail.push(g);joint=g;
}

/* Sound, buttons, controls */
let audio;
function meow(){
 audio=audio||new (window.AudioContext||window.webkitAudioContext)();audio.resume();
 const t=audio.currentTime,o=audio.createOscillator(),g=audio.createGain(),f=audio.createBiquadFilter();
 o.type='sawtooth';f.type='bandpass';f.frequency.value=1300;f.Q.value=2;
 o.frequency.setValueAtTime(520,t);o.frequency.linearRampToValueAtTime(880,t+.2);o.frequency.linearRampToValueAtTime(450,t+.7);
 g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(.3,t+.08);g.gain.linearRampToValueAtTime(0,t+.7);
 o.connect(f).connect(g).connect(audio.destination);o.start(t);o.stop(t+.72);
 talk=.8;
}
let mode='Sit',talk=0,jumpT=0,petT=0,angle=0;
function setMode(m){
 if(["Sit","Stand","Walk","Wave","Sleep","Eat"].includes(m)) mode=m;
}
function jump(){
 if(mode==="Sleep") mode="Sit";
 jumpT=1;
}
function pet(){
 petT=1.5;
 meow();
}
function feed(){
 mode="Eat";
 talk=2.5;
 meow();
 setTimeout(()=>{if(mode==="Eat")mode="Sit";},2500);
}
window.CodeBuddyPet3D={setMode,jump,pet,meow,feed};
setMode("Sit");
setMode('Sit');
let yaw=.25,pitch=.18,dist=11,drag=null,moved=0;const look=V(0,0,0),ray=new THREE.Raycaster();
const el=renderer.domElement;
el.onpointerdown=e=>{drag=[e.clientX,e.clientY];moved=0;el.setPointerCapture(e.pointerId)};
el.onpointermove=e=>{
 const rect=canvas.getBoundingClientRect();
 look.set((e.clientX-rect.left)/rect.width-.5,(e.clientY-rect.top)/rect.height-.5,0);
 if(!drag)return;const dx=e.clientX-drag[0],dy=e.clientY-drag[1];
 moved+=Math.abs(dx)+Math.abs(dy);yaw-=dx*.008;pitch=THREE.MathUtils.clamp(pitch+dy*.005,0,1.2);drag=[e.clientX,e.clientY]};
el.onpointerup=e=>{drag=null;if(moved>6)return;
 const rect=canvas.getBoundingClientRect();
 ray.setFromCamera({
  x:(e.clientX-rect.left)/rect.width*2-1,
  y:-(e.clientY-rect.top)/rect.height*2+1
 },camera);
 if(ray.intersectObject(root,true).length){petT=1.5;meow()}};
el.onpointercancel=()=>drag=null;
el.addEventListener('wheel',e=>{dist=THREE.MathUtils.clamp(dist+e.deltaY*.01,6,20)},{passive:true});

/* Animation */
let stand=0,sleep=0,wave=0,walk=0,last=0;const target=V(0,1.9,0);
function frame(ms){
 const t=ms/1000,dt=Math.min(.05,t-last);last=t;
 const k=1-Math.exp(-dt*5);
 stand=lerp(stand,mode=='Stand'||mode=='Walk'?1:0,k);
 sleep=lerp(sleep,mode=='Sleep'?1:0,k);
 wave=lerp(wave,mode=='Wave'?1:0,k);
 walk=lerp(walk,mode=='Walk'?1:0,k);
 talk=Math.max(0,talk-dt);petT=Math.max(0,petT-dt);jumpT=Math.max(0,jumpT-dt*1.3);

 if(mode=='Walk')angle+=dt*.6;else angle=Math.atan2(Math.sin(angle),Math.cos(angle))*(1-k*.5);
 const R=2.6,px=Math.sin(angle)*R,pz=Math.cos(angle)*R-R;
 root.position.x=lerp(root.position.x,px,k);root.position.z=lerp(root.position.z,pz,k);
 const heading=mode=='Walk'?angle+Math.PI/2:0,diff=heading-root.rotation.y;
 root.rotation.y+=Math.atan2(Math.sin(diff),Math.cos(diff))*k;
 root.position.y=Math.sin((1-jumpT)*Math.PI)*(jumpT>0?1.6:0)+walk*Math.abs(Math.sin(t*7))*.07;

 const breathe=Math.sin(t*(mode=='Sleep'?1.5:2.6))*.02;
 body.position.set(0,lerp(1.33,1.5,stand)-sleep*.3,lerp(-.05,0,stand));
 body.rotation.x=lerp(-1.05,0,stand)*(1-sleep*.6);
 body.scale.setScalar(1+breathe);
 head.position.set(0,lerp(2.75,2.5,stand)-sleep*1.2+breathe,lerp(.5,1.4,stand)+sleep*.6);
 const eating = mode==="Eat" ? 1 : 0;
 head.rotation.set(
  look.y*.5*(1-sleep)+sleep*.35 + eating*(.35+Math.sin(t*12)*.12),
  look.x*.8*(1-sleep),
  Math.sin(t*.8)*.05+.12*(1-stand)+(petT>0?Math.sin(t*9)*.08:0)
 );

 const blink=(t%3.7<.13||sleep>.5||petT>0)?.08:1;
 eyes.forEach(e=>e.scale.y=lerp(e.scale.y,blink,.5));
 ears.forEach((e,i)=>e.rotation.x=(Math.sin(t*1.7+i*2)>.96?.18:0)-sleep*.3);
 mouth.scale.y=talk>0?1+Math.sin(talk*4)*.6:(sleep>.5?.15:.9);

 front.forEach(f=>{
  const s=f.userData.s,step=Math.sin(t*7+(s>0?0:Math.PI));
  const y=lerp(1.35,1.3,stand)-sleep*.75;
  f.position.set(s*.4,y,lerp(.55,.75,stand));
  f.rotation.set(step*.45*walk-sleep*1.25,0,0);
  f.scale.y=y/1.33*(1-sleep)+sleep*.85;
  if(s>0){f.rotation.x-=wave*(1.8+Math.sin(t*8)*.3);f.rotation.z=wave*.25}
 });
 hind.forEach(h=>{
  const u=h.userData,s=u.s,y=lerp(.62,1.3,stand)-sleep*.15*(1-stand);
  h.position.set(s*lerp(.7,.48,stand),y,lerp(-.25,-.72,stand));
  h.rotation.x=Math.sin(t*7+(s>0?Math.PI:0))*.45*walk;
  const drop=Math.max(.3,y-.13);
  u.shin.scale.y=drop*.8;u.shin.position.y=-drop*.55;
  u.paw.position.set(0,-(y-.17),lerp(.8,.1,stand));
  u.thigh.scale.set(lerp(.36,.27,stand),lerp(.55,.46,stand),lerp(.6,.4,stand));
 });

 tail[0].parent.position.set(0,lerp(.45,1.7,stand),lerp(-.75,-.95,stand));
 const swish=Math.sin(t*(2+petT*4))*(1-sleep*.9);
 tail.forEach((g,i)=>{
  g.rotation.z=i==0?lerp(1.35,0,stand):lerp(i>2?-.19:0,0,stand)+swish*.06;
  g.rotation.x=i==0?lerp(-.3,-.9,stand):lerp(0,.08,stand);
 });

 target.lerp(V(root.position.x,1.9,root.position.z),k*.5);
 const d=dist*Math.max(1,.85/camera.aspect);
 camera.position.set(target.x+Math.sin(yaw)*Math.cos(pitch)*d,target.y+Math.sin(pitch)*d,target.z+Math.cos(yaw)*Math.cos(pitch)*d);
 camera.lookAt(target);
 renderer.render(scene,camera);
 requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

})();
