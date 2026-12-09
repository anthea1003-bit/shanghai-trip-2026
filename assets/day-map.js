import * as THREE from '../vendor/three/three.module.min.js';
import {createMap, createRenderer, projectLabel, observeMap, disposeMapResources} from './map.js';

// Exact Web Mercator pixel → board conversion, shared with the offline manifest.
export function boardPoint(point, config) {
  const size = 256 * 2 ** config.panel.zoom;
  const latitude = point.lat * Math.PI / 180;
  const pixel = [((point.lon + 180) / 360 * size - config.panel.origin[0]) * config.panel.scale,
    ((1 - Math.asinh(Math.tan(latitude)) / Math.PI) / 2 * size - config.panel.origin[1]) * config.panel.scale];
  return new THREE.Vector3((pixel[0] / config.width - .5) * config.board.width,
    config.board.surfaceY, (pixel[1] / config.height - .5) * config.board.height);
}

export async function initializeDayMaps(places) {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const controllers = [];
  const debug = window.__dayMaps = {maps:[], peakContexts:0};
  const count = () => controllers.filter(c => c.live).length;
  Object.defineProperty(debug, 'liveContexts', {enumerable:true, get:count});
  const distance = c => {
    const rect = c.stage.getBoundingClientRect();
    return Math.abs((rect.top + rect.bottom) / 2 - innerHeight / 2);
  };
  function acquire(controller) {
    if (controller.live) return;
    // Includes the opening schematic. Release GPU resources before acquiring another context.
    if (count() >= 2) controllers.filter(c => c.live).sort((a,b) => distance(b)-distance(a))[0].dispose('evicted');
    controller.live = true;
    debug.peakContexts = Math.max(debug.peakContexts, count());
  }
  const summaryStage = document.querySelector('#map-stage');
  let summary = null, summaryFrames = 0;
  const summaryState = {id:'overview', visible:false, mode:'static'};
  Object.defineProperties(summaryState, {
    initialized:{enumerable:true,get:()=>summary?.mode === 'webgl'},
    running:{enumerable:true,get:()=>summary?.running || false},
    frames:{enumerable:true,get:()=>summaryFrames + (summary?.frames || 0)},
    contextCount:{enumerable:true,get:count}
  });
  const opening = {stage:summaryStage,live:false,dispose(reason) {
    summaryFrames += summary?.frames || 0; summary?.dispose?.(); summary=null;
    opening.live=false; summaryState.mode=reason;
  },ensure() {
    if (opening.live || document.hidden) return;
    acquire(opening); summary=createMap(places);
    if (summary.mode !== 'webgl') opening.live=false;
    summaryState.mode=summary.mode;
  }};
  controllers.push(opening); debug.maps.push(summaryState);
  new IntersectionObserver(([entry]) => {
    summaryState.visible=entry.isIntersecting;
    if (entry.isIntersecting) opening.ensure();
  }).observe(summaryStage);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && summaryState.visible) opening.ensure();
  });
  let manifest;
  try {
    const response=await fetch(new URL('./maps/manifest.json',import.meta.url));
    if (!response.ok) return;
    manifest=await response.json();
  } catch { return; }

  for (const figure of document.querySelectorAll('[data-day-map]')) {
    const id=figure.dataset.dayMap, config=manifest.interactive[id];
    const stage=figure.querySelector('.day-map-viewport');
    const fallback=figure.querySelector('.day-map-fallback');
    const labels=figure.querySelector('.day-map-labels');
    const enable=figure.querySelector('[data-map-action="enable"]');
    const controls=[...figure.querySelectorAll('[data-map-action]')].filter(b=>b!==enable);
    const state={id,initialized:false,initializing:false,running:false,frames:0,visible:false,mode:'static',zoom:1,yaw:0,pitch:1.08};
    Object.defineProperty(state,'contextCount',{enumerable:true,get:count});
    debug.maps.push(state);
    let renderer=null,scene=null,camera=null,group=null,texture=null,canvas=null;
    let entries=[],frame=0,dirty=true,generation=0,active=false,failed=false,events=null;
    const controller={stage,live:false,dispose,ensure}; controllers.push(controller);
    enable.hidden=false;
    function updateButtons() {
      for (const button of controls) button.disabled=!state.initialized;
      enable.hidden=state.initialized;
    }
    updateButtons();
    function dispose(reason='static') {
      generation++;cancelAnimationFrame(frame);frame=0;events?.abort();events=null;
      if (renderer) disposeMapResources(renderer,scene);
      texture?.dispose();renderer=null;scene=null;texture=null;entries=[];
      labels.replaceChildren();labels.hidden=true;fallback.hidden=false;
      controller.live=false;state.initialized=false;state.initializing=false;state.running=false;state.mode=reason;
      updateButtons();
    }
    function schedule() {
      dirty=true;
      if (!state.visible || document.hidden || !state.initialized || frame) return;
      state.running=true;
      frame=requestAnimationFrame(() => {
        frame=0;state.running=false;
        if (!state.visible || document.hidden || !renderer || !dirty) return;
        try {draw();dirty=false;} catch {failed=true;dispose('failed');}
      });
    }
    function view() {
      const w=stage.clientWidth,h=stage.clientHeight,aspect=w/h;
      const halfH=Math.max(config.board.height*.62,config.board.width/aspect*.59);
      camera.left=-halfH*aspect/state.zoom;camera.right=halfH*aspect/state.zoom;
      camera.top=halfH/state.zoom;camera.bottom=-halfH/state.zoom;camera.updateProjectionMatrix();
      // At high zoom, centre the verified city cluster, rather than the empty regional midpoint.
      const city=config.points.filter(p=>id!=='2'||p.id!=='qibao').map(p=>boardPoint(p,config));
      const target=city.reduce((sum,p)=>sum.add(p),new THREE.Vector3()).multiplyScalar(1/city.length);
      target.multiplyScalar(Math.min(1,(state.zoom-1)/1.4));target.y=0;
      const radius=32, horizontal=Math.cos(state.pitch)*radius;
      camera.position.set(target.x+Math.sin(state.yaw)*horizontal,Math.sin(state.pitch)*radius,target.z+Math.cos(state.yaw)*horizontal);
      camera.lookAt(target);camera.updateMatrixWorld();
    }
    function draw() {
      view();group.updateMatrixWorld();labels.hidden=false;
      const occupied=[],w=stage.clientWidth,h=stage.clientHeight;
      for (const entry of entries) {
        const {x,y,depth}=projectLabel(entry.point,group,camera,w,h);
        const el=entry.element,ew=el.offsetWidth||70,eh=el.offsetHeight||26;
        const candidates=[{dx:0,dy:0}];
        if (state.zoom>=1.8 && entry.leader) {
          for (const dy of [-36,36,-72,72,-108,108]) for (const dx of [0,-80,80]) candidates.push({dx,dy});
        }
        let chosen=null;
        if (depth>=-1&&depth<=1&&x>=0&&x<=w&&y>=0&&y<=h) for(const offset of candidates) {
          const left=x+offset.dx-ew/2,top=y+offset.dy-eh;
          const outside=left<0||left+ew>w||top<0||top+eh>h;
          const overlaps=occupied.some(b=>left<b.x+b.w+4&&left+ew+4>b.x&&top<b.y+b.h+4&&top+eh+4>b.y);
          if (!outside&&!overlaps) {chosen={...offset,x:left,y:top,w:ew,h:eh};break;}
        }
        el.style.visibility=chosen?'visible':'hidden';
        el.style.left=`${x+(chosen?.dx||0)}px`;el.style.top=`${y+(chosen?.dy||0)}px`;
        if (chosen) occupied.push(chosen);
        if(entry.leader){
          const dx=chosen?.dx||0,dy=chosen?.dy||0;
          entry.leader.hidden=!chosen||(!dx&&!dy);
          entry.leader.style.left=`${x}px`;entry.leader.style.top=`${y}px`;
          entry.leader.style.width=`${Math.hypot(dx,dy)}px`;
          entry.leader.style.transform=`rotate(${Math.atan2(dy,dx)}rad)`;
        }
      }
      // Only show non-overlapping number badges; the shifted name labels retain every number.
      const badges=[];
      for(const entry of entries) if(entry.badge){
        const p=projectLabel(entry.badge.position,group,camera,w,h);
        const size=.43*stage.clientHeight/(camera.top-camera.bottom);
        entry.badge.visible=!badges.some(b=>Math.hypot(p.x-b.x,p.y-b.y)<(size+b.size)/2);
        if(entry.badge.visible)badges.push({...p,size});
      }
      renderer.render(scene,camera);fallback.hidden=true;state.frames++;
    }
    function label(text,point,className='day-map-pin-label') {
      const element=document.createElement('span');element.className=className;element.textContent=text;
      let leader=null;
      if(className==='day-map-pin-label') {
        leader=document.createElement('span');leader.className='day-map-label-leader';leader.hidden=true;labels.append(leader);
      }
      labels.append(element);entries.push({element,point,leader});return element;
    }
    function build(loaded) {
      texture=loaded;texture.colorSpace=THREE.SRGBColorSpace;
      texture.anisotropy=Math.min(4,renderer.capabilities.getMaxAnisotropy());
      const width=config.board.width,height=config.board.height,top=config.board.surfaceY;
      const board=new THREE.Mesh(new THREE.BoxGeometry(width,.36,height),new THREE.MeshLambertMaterial({color:0xb49b70}));
      board.position.y=top-.19;group.add(board);
      const surface=new THREE.Mesh(new THREE.PlaneGeometry(width,height),new THREE.MeshBasicMaterial({map:texture}));
      surface.rotation.x=-Math.PI/2;surface.position.y=top;group.add(surface);
      const accent=new THREE.Color(config.color), pinMaterial=new THREE.MeshLambertMaterial({color:accent});
      const points=new Map();
      config.points.forEach(point => {
        const position=boardPoint(point,config);points.set(point.id,position);
        const stem=new THREE.Mesh(new THREE.CylinderGeometry(.035,.055,.43,8),pinMaterial);
        stem.position.copy(position);stem.position.y+=.215;group.add(stem);
        const head=new THREE.Mesh(new THREE.SphereGeometry(.15,12,8),pinMaterial);
        head.position.copy(position);head.position.y+=.49;group.add(head);
        // The number is part of the pin, with a billboard texture to stay readable while orbiting.
        const glyph=document.createElement('canvas');glyph.width=64;glyph.height=64;
        const ctx=glyph.getContext('2d');ctx.fillStyle=config.color;ctx.beginPath();ctx.arc(32,32,29,0,Math.PI*2);ctx.fill();
        ctx.strokeStyle='#fff8e6';ctx.lineWidth=3;ctx.stroke();ctx.fillStyle='#fff8e6';ctx.font='bold 38px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(String(point.number),32,34);
        const sprite=new THREE.Sprite(new THREE.SpriteMaterial({map:new THREE.CanvasTexture(glyph),depthTest:false}));
        sprite.position.copy(position);sprite.position.y+=.64;sprite.scale.set(.43,.43,1);group.add(sprite);
        const element=label(`${point.number}　${point.name}`,position.clone().add(new THREE.Vector3(0,.99,0)));
        entries.at(-1).badge=sprite;
        if (point.subtitle) {const sub=document.createElement('small');sub.textContent=point.subtitle;element.append(sub);}
      });
      for (const route of config.routes) {
        const start=points.get(route.from).clone(),end=points.get(route.to).clone();
        start.y+=.08;end.y+=.08;
        const mid=start.clone().add(end).multiplyScalar(.5);mid.y+=Math.min(.65,start.distanceTo(end)*.12);
        const curve=new THREE.QuadraticBezierCurve3(start,mid,end);
        const material=route.type==='metro'?new THREE.LineBasicMaterial({color:accent}):new THREE.LineDashedMaterial({color:accent,dashSize:.12,gapSize:.09});
        const line=new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve.getPoints(80)),material);
        line.computeLineDistances();group.add(line);
        if (route.type==='metro') label(route.label||'地鐵 2 號線',curve.getPoint(.5).add(new THREE.Vector3(0,.2,0)),'day-map-route-label');
      }
      if (config.airport) {
        const position=new THREE.Vector3(...config.airport.board);
        const direction=new THREE.Vector3(.8,0,.6).normalize();
        group.add(new THREE.ArrowHelper(direction,position,.65,accent,.19,.14));
        label(config.airport.label,position.clone().add(new THREE.Vector3(-.65,.15,0)),'day-map-route-label');
      }
    }
    function ensure() {
      if (controller.live||failed||!state.visible||document.hidden||(reduced.matches&&!active)) return;
      acquire(controller);state.initializing=true;state.mode='loading';
      try {
      const token=++generation;canvas=document.createElement('canvas');
      canvas.setAttribute('role','img');canvas.setAttribute('aria-label',`12/${Number(id)+3} 立體路線地圖`);
      renderer=createRenderer(canvas,2);
      if (!renderer) {failed=true;dispose('unavailable');return;}
      scene=new THREE.Scene();group=new THREE.Group();scene.add(group);
      scene.add(new THREE.HemisphereLight(0xfff6dc,0x806b50,2));
      const light=new THREE.DirectionalLight(0xffffff,2);light.position.set(-8,14,5);scene.add(light);
      camera=new THREE.OrthographicCamera(-10,10,10,-10,.1,100);
      renderer.setSize(stage.clientWidth,stage.clientHeight,false);stage.prepend(canvas);
      events=new AbortController();
      bindGestures(events.signal);
      canvas.addEventListener('webglcontextlost',event=>{event.preventDefault();failed=true;dispose('context-lost');},{signal:events.signal});
      new THREE.TextureLoader().load(new URL(`../${config.image}`,import.meta.url).href, loaded=>{
        if (token!==generation) {loaded.dispose();return;}
        try {build(loaded);state.initializing=false;state.initialized=true;state.mode='webgl';updateButtons();schedule();}
        catch {failed=true;dispose('failed');}
      },undefined,()=>{if(token===generation){failed=true;dispose('failed');}});
      } catch {failed=true;dispose('failed');}
    }
    function zoom(factor) {state.zoom=Math.max(1,Math.min(6,state.zoom*factor));schedule();}
    function bindGestures(signal) {
      let pointer=null,startX=0,startY=0,startYaw=0,startPitch=0,pinch=0,pinchZoom=1;
      canvas.addEventListener('pointerdown',event=>{
        if (event.button!==0 || pointer!==null) return;
        pointer=event.pointerId;startX=event.clientX;startY=event.clientY;startYaw=state.yaw;startPitch=state.pitch;
        if(event.pointerType==='mouse') canvas.setPointerCapture(event.pointerId);
      },{signal});
      canvas.addEventListener('pointermove',event=>{
        if (pointer!==event.pointerId||pinch) return;
        const dx=event.clientX-startX,dy=event.clientY-startY;
        if(event.pointerType==='touch'&&Math.abs(dy)>Math.abs(dx)) return;
        state.yaw=startYaw-dx*.007;
        if(event.pointerType!=='touch')state.pitch=Math.max(.5,Math.min(1.46,startPitch+dy*.005));
        schedule();
      },{signal});
      for (const type of ['pointerup','pointercancel','lostpointercapture']) canvas.addEventListener(type,()=>{pointer=null;},{signal});
      const separation=touches=>Math.hypot(touches[0].clientX-touches[1].clientX,touches[0].clientY-touches[1].clientY);
      canvas.addEventListener('touchstart',event=>{
        if(event.touches.length===2){event.preventDefault();pinch=separation(event.touches);pinchZoom=state.zoom;pointer=null;}
      },{passive:false,signal});
      canvas.addEventListener('touchmove',event=>{
        // One finger is never prevented: native vertical page scrolling owns that gesture.
        if(event.touches.length===2&&pinch){event.preventDefault();state.zoom=Math.max(1,Math.min(6,pinchZoom*separation(event.touches)/pinch));schedule();}
      },{passive:false,signal});
      for(const type of ['touchend','touchcancel'])canvas.addEventListener(type,event=>{if(event.touches.length<2)pinch=0;},{signal});
      canvas.addEventListener('wheel',event=>{
        if(!event.ctrlKey&&!event.metaKey)return;
        event.preventDefault();zoom(Math.exp(-event.deltaY*.004));
      },{passive:false,signal});
    }
    figure.addEventListener('click',event=>{
      const action=event.target.closest('[data-map-action]')?.dataset.mapAction;
      if(action==='enable'){active=true;failed=false;ensure();}
      if(action==='zoom-in')zoom(1.45);
      if(action==='zoom-out')zoom(1/1.45);
      if(action==='reset'){state.zoom=1;state.yaw=0;state.pitch=1.08;schedule();}
    });
    observeMap(stage,visible=>{
      state.visible=visible;
      if(visible){ensure();schedule();}else{cancelAnimationFrame(frame);frame=0;state.running=false;}
    },()=>{if(renderer){try{renderer.setSize(stage.clientWidth,stage.clientHeight,false);schedule();}catch{failed=true;dispose('failed');}}},()=>{
      if(document.hidden){cancelAnimationFrame(frame);frame=0;state.running=false;}
      else if(state.visible){ensure();schedule();}
    });
    reduced.addEventListener('change',()=>{
      if(reduced.matches&&!active)dispose('reduced-motion');
      else if(state.visible)ensure();
    });
  }
}
