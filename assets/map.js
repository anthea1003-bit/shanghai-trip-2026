import * as THREE from '../vendor/three/three.module.min.js';

// Shared renderer setup, projection, visibility subscription and resource teardown.
export function createRenderer(canvas, ratio = 1.7) {
  let context;
  try { context = canvas.getContext('webgl2', {alpha:true, antialias:true}); } catch { return null; }
  if (!context) return null;
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({canvas, context, alpha:true, antialias:true});
    renderer.setPixelRatio(Math.min(devicePixelRatio, ratio));
    renderer.setClearColor(0xeee3c9, 0);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
  } catch {renderer?.dispose();context.getExtension('WEBGL_lose_context')?.loseContext();return null;}
  return renderer;
}

export function projectLabel(point, group, camera, width, height) {
  const p = point.clone().applyMatrix4(group.matrixWorld).project(camera);
  return {x:(p.x*.5+.5)*width, y:(-p.y*.5+.5)*height, depth:p.z};
}

export function observeMap(stage, onVisible, onResize, onVisibility) {
  const resize = new ResizeObserver(onResize);
  const intersection = new IntersectionObserver(([entry]) => onVisible(entry.isIntersecting), {threshold:0});
  resize.observe(stage); intersection.observe(stage);
  document.addEventListener('visibilitychange', onVisibility);
  return () => {
    resize.disconnect(); intersection.disconnect();
    document.removeEventListener('visibilitychange', onVisibility);
  };
}

export function disposeMapResources(renderer, scene) {
  const geometries = new Set(), materials = new Set(), textures = new Set();
  scene?.traverse(object => {
    if (object.geometry) geometries.add(object.geometry);
    for (const material of (Array.isArray(object.material) ? object.material : [object.material])) {
      if (!material) continue;
      materials.add(material);
      for (const value of Object.values(material)) if (value?.isTexture) textures.add(value);
    }
  });
  for (const resource of [...textures, ...materials, ...geometries]) resource.dispose();
  renderer.dispose(); renderer.forceContextLoss(); renderer.domElement.remove();
}

// WGS84 → monotone schematic coordinates. Longitude/latitude order is preserved.
export function project(lon, lat) {
  const compress = (delta, scale) => Math.sign(delta) * Math.log1p(Math.abs(delta) / 0.012) * scale;
  return [compress(lon - 121.477, 1.6), -compress(lat - 31.228, 1.5)];
}

export function createMap(places, {recoverSetup = false} = {}) {
  const stage = document.querySelector('#map-stage');
  const fallback = document.querySelector('#map-fallback');
  const labelLayer = document.querySelector('#map-labels');
  const toggle = document.querySelector('#rotation-toggle');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const debug = window.__mapDebug = {frames:0, running:false, visible:false, mode:'static', reducedMotion:reduced.matches, paused:false, rotation:0, points:places.length};
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-label', '上海三日立體示意地圖');
  canvas.setAttribute('role', 'img');
  const renderer = createRenderer(canvas);
  if (!renderer) return debug;
  const events = new AbortController();
  const listen = (target, type, listener) => target.addEventListener(type, listener, {signal:events.signal});
  const scene = new THREE.Scene();
  let frame=0, unobserve=()=>{};
  try {
  stage.prepend(canvas);
  const camera = new THREE.OrthographicCamera(-9,9,6,-6,.1,100);
  camera.position.set(0,13,12);
  camera.lookAt(0,0,0);
  const island = new THREE.Group();
  scene.add(island);
  scene.add(new THREE.HemisphereLight(0xfff6db,0x647b69,2.0));
  const sun = new THREE.DirectionalLight(0xffedce,1.7);
  sun.position.set(-5,12,7); scene.add(sun);
  const materials = {};
  const mat = color => materials[color] ||= new THREE.MeshLambertMaterial({color,flatShading:true});
  const mesh = (geometry,color,x,y,z) => {
    const m = new THREE.Mesh(geometry,mat(color));
    m.position.set(x,y,z); island.add(m); return m;
  };
  const boundary=[[-6,-3],[-4.3,-4.7],[1,-4.8],[5,-3.6],[6.6,0],[6.4,4],[2.3,4.8],[-4.5,4.6],[-6.7,1]];
  const shape = new THREE.Shape();
  boundary.forEach(([x,z],i)=>i?shape.lineTo(x,-z):shape.moveTo(x,-z));
  shape.closePath();
  const landGeometry = new THREE.ExtrudeGeometry(shape,{depth:.55,bevelEnabled:true,bevelSegments:1,steps:1,bevelSize:.16,bevelThickness:.13});
  landGeometry.rotateX(-Math.PI/2);
  mesh(landGeometry,0xd9c796,0,-.55,0);
  const topGeometry = new THREE.ShapeGeometry(shape); topGeometry.rotateX(-Math.PI/2);
  mesh(topGeometry,0xe5d5ab,0,.15,0);
  function river(coords,width) {
    const points=coords.map(([lon,lat])=>{const [x,z]=project(lon,lat);return new THREE.Vector3(x,.185,z);});
    const curve=new THREE.CatmullRomCurve3(points);
    const verts=[]; const indices=[];
    for(let i=0;i<=100;i++){
      const p=curve.getPoint(i/100),t=curve.getTangent(i/100);
      const n=new THREE.Vector3(-t.z,0,t.x).normalize().multiplyScalar(width/2);
      verts.push(p.x+n.x,p.y,p.z+n.z,p.x-n.x,p.y,p.z-n.z);
      if(i<100){const a=i*2;indices.push(a,a+2,a+1,a+1,a+2,a+3);}
    }
    const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.Float32BufferAttribute(verts,3));geo.setIndex(indices);geo.computeVertexNormals();
    const m=new THREE.Mesh(geo,new THREE.MeshBasicMaterial({color:0x6c9c9b,side:THREE.DoubleSide}));island.add(m);
  }
  river([[121.443,31.168],[121.464,31.186],[121.486,31.204],[121.499,31.224],[121.503,31.243],[121.518,31.260],[121.54,31.28]],.48);
  river([[121.414,31.251],[121.440,31.245],[121.454,31.243],[121.465,31.241],[121.477,31.245],[121.493,31.246],[121.505,31.245]],.22);
  // Sparse, deliberately generic decorative buildings and trees; not extra landmarks.
  [[-4.8,-1.2],[-3.7,-2.2],[-2.6,-2.7],[-4.8,1.7],[3.5,-2.3],[4.4,1.7],[2.8,3.6],[-2.6,3.5],[-1.2,-3.6]].forEach(([x,z],i)=>{
    mesh(new THREE.CylinderGeometry(.06,.08,.42,5),0x8d6745,x,.4,z);
    mesh(new THREE.IcosahedronGeometry(.35+(i%3)*.045,0),i%3?0x567b56:0xc99c4b,x,.85,z);
  });
  [[-3.3,.2],[-2.8,.6],[3.4,1.1],[3.9,.7],[-1.5,-2.8],[.1,2.8]].forEach(([x,z],i)=>{
    mesh(new THREE.BoxGeometry(.45,.43,.55),0xf4e6c6,x,.37,z);
    const roof=mesh(new THREE.ConeGeometry(.45,.3,4),0xa84c35,x,.73,z);roof.rotation.y=Math.PI/4;
  });
  const bridge=mesh(new THREE.BoxGeometry(.85,.15,.3),0xa84c35,1.65,.32,-1.55);bridge.rotation.y=-.35;
  [[-3.8,-3.4],[4.6,-1.8]].forEach(([x,z])=>{
    for(let i=0;i<3;i++)mesh(new THREE.IcosahedronGeometry(.28+(i%2)*.12,1),0xfff5de,x+i*.32,1.7,z);
  });
  const colors=[0xac3d2b,0x234740,0x366a7b];
  const labels=[];
  const named=new Set(['airport','qibao','yuyuan','nanjing','tianzifang','sihang','shuangliao','jialing-road','longyang']);
  places.forEach(place=>{
    const [x,z]=project(place.lon,place.lat);
    place.days.forEach((day,i)=>{
      // Shared-day markers use concentric rings at the same verified coordinate.
      const ring=mesh(new THREE.TorusGeometry(.115+i*.075,.025,5,14),colors[day-1],x,.23,z);ring.rotation.x=Math.PI/2;
    });
    mesh(new THREE.CylinderGeometry(.022,.022,.45,5),0x234740,x,.45,z);
    mesh(new THREE.IcosahedronGeometry(.105,1),colors[place.days[0]-1],x,.73,z);
    if(named.has(place.id)){
      const label=document.createElement('span');label.className='map-pin-label';label.dataset.day=place.days[0];label.textContent=place.name;labelLayer.append(label);
      labels.push({element:label,point:new THREE.Vector3(x,.95,z)});
    }
  });
  for(const [text,point] of [['N ↑',new THREE.Vector3(0,.4,-4.5)],['黃浦江',new THREE.Vector3(2.8,.4,.1)],['蘇州河',new THREE.Vector3(-2.7,.4,-1.5)]]) {
    const element=document.createElement('span');element.className='map-pin-label map-water-label';element.textContent=text;labelLayer.append(element);labels.push({element,point});
  }
  let inView=false, userPaused=false, dragging=false, last=0, lost=false;
  let dirty=true;
  const canDraw=()=>inView&&!document.hidden&&!lost;
  const auto=()=>!reduced.matches&&!userPaused&&!dragging;
  function draw(){
    renderer.render(scene,camera);fallback.hidden=true;debug.frames++;debug.rotation=island.rotation.y;debug.triangles=renderer.info.render.triangles;
    const w=stage.clientWidth,h=stage.clientHeight;
    island.updateMatrixWorld();
    const occupied=[];
    for(const label of labels){
      const {x,y}=projectLabel(label.point,island,camera,w,h);
      const width=label.element.offsetWidth||54;
      // Suppress crowded names; every verified place remains in the three day lists below.
      const box={x:x-width/2,y:y-24,w:width,h:24};
      const overlaps=occupied.some(a=>box.x<a.x+a.w+5&&box.x+box.w+5>a.x&&box.y<a.y+a.h+5&&box.y+box.h+5>a.y);
      label.element.style.visibility=overlaps?'hidden':'visible';
      if(!overlaps)occupied.push(box);
      label.element.style.left=`${x}px`;label.element.style.top=`${y}px`;
    }
    dirty=false;
  }
  function tick(time){
    frame=0;debug.reducedMotion=reduced.matches;toggle.hidden=reduced.matches;
    if(!canDraw()){debug.running=false;return;}
    if(auto()){island.rotation.y+=Math.min((time-last)||16,40)*.000035;dirty=true;}
    last=time;
    if(dirty)draw();
    if(auto()){debug.running=true;frame=requestAnimationFrame(tick);}else{debug.running=false;}
  }
  function sync(){
    cancelAnimationFrame(frame);frame=0;debug.visible=inView;debug.reducedMotion=reduced.matches;debug.paused=userPaused;
    if(canDraw()&&(auto()||dirty)){debug.running=true;last=performance.now();frame=requestAnimationFrame(tick);}else debug.running=false;
  }
  function resize(){
    const w=stage.clientWidth,h=stage.clientHeight;
    renderer.setSize(w,h,false);
    const aspect=w/h;
    const halfW=Math.max(7.5,5.6*aspect),halfH=halfW/aspect;
    camera.left=-halfW;camera.right=halfW;camera.top=halfH;camera.bottom=-halfH;camera.updateProjectionMatrix();dirty=true;sync();
  }
  unobserve=observeMap(stage,visible=>{inView=visible;dirty=true;sync();},resize,sync);
  listen(reduced,'change',()=>{dirty=true;toggle.hidden=reduced.matches;sync();});
  toggle.hidden=reduced.matches;
  toggle.textContent=userPaused?'繼續自轉':'暫停自轉';
  toggle.setAttribute('aria-pressed',String(userPaused));
  listen(toggle,'click',()=>{userPaused=!userPaused;toggle.textContent=userPaused?'繼續自轉':'暫停自轉';toggle.setAttribute('aria-pressed',String(userPaused));sync();});
  let startX=0,startY=0,startRotation=0,pointer=null;
  listen(canvas,'pointerdown',event=>{
    if(event.button!==0)return;
    pointer=event.pointerId;startX=event.clientX;startY=event.clientY;startRotation=island.rotation.y;dragging=true;
    // No preventDefault and no capture for touch: vertical page scrolling stays native.
    if(event.pointerType==='mouse')canvas.setPointerCapture(event.pointerId);
    sync();
  });
  listen(canvas,'pointermove',event=>{
    if(!dragging||event.pointerId!==pointer)return;
    const dx=event.clientX-startX,dy=event.clientY-startY;
    if(event.pointerType==='touch'&&Math.abs(dy)>Math.abs(dx))return;
    island.rotation.y=startRotation+dx*.006;dirty=true;sync();
  });
  const end=()=>{dragging=false;pointer=null;sync();};
  listen(canvas,'pointerup',end);listen(canvas,'pointercancel',end);listen(canvas,'lostpointercapture',end);
  listen(canvas,'webglcontextlost',event=>{
    event.preventDefault();lost=true;cancelAnimationFrame(frame);debug.mode='static';debug.running=false;canvas.hidden=true;fallback.hidden=false;labelLayer.hidden=true;toggle.hidden=true;
  });
  listen(canvas,'webglcontextrestored',()=>{lost=false;canvas.hidden=false;fallback.hidden=true;labelLayer.hidden=false;toggle.hidden=reduced.matches;debug.mode='webgl';dirty=true;sync();});
  // Lifecycle handle is used only by the itinerary's context budget manager.
  // The home page never calls it; its scene, controls and animation remain unchanged.
  Object.defineProperty(debug,'dispose',{value:()=>{
    lost=true;cancelAnimationFrame(frame);unobserve();events.abort();
    disposeMapResources(renderer,scene);labelLayer.replaceChildren();
    labelLayer.hidden=false;fallback.hidden=false;toggle.hidden=true;
    debug.mode='static';debug.running=false;
  }});
  debug.mode='webgl';resize();
  return debug;
  } catch(error) {
    // Only the itinerary opts into setup recovery; keep the home page's default path.
    if(recoverSetup) {
      cancelAnimationFrame(frame);unobserve();events.abort();
      disposeMapResources(renderer,scene);labelLayer.replaceChildren();
      labelLayer.hidden=false;fallback.hidden=false;toggle.hidden=true;
      debug.mode='static';debug.running=false;
    }
    throw error;
  }
}
