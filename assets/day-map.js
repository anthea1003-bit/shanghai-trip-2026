import * as THREE from '../vendor/three/three.module.min.js';
import {createMap, createRenderer, projectLabel, observeMap, disposeMapResources} from './map.js';

// Single source for browser layout and scripts/verify_day_map_view.mjs (no DOM needed).
export const DEFAULT_VIEW = Object.freeze({
  pitch: 50 * Math.PI / 180, yaw: 20 * Math.PI / 180, zoom: 1,
  widthFraction: .92, minHeight: 300, verticalPadding: 56,
  radius: 32, near: .1, far: 100, thickness: .64,
  stemHeight: .8, headRadius: .22, badgeHeight: 1.02, badgePixels: 32
});
export function defaultLayout(config, width) {
  const {pitch,yaw,widthFraction,minHeight,verticalPadding} = DEFAULT_VIEW;
  const projectedWidth = Math.cos(yaw)*config.board.width + Math.sin(yaw)*config.board.height;
  const projectedHeight = Math.sin(pitch)*(Math.sin(yaw)*config.board.width + Math.cos(yaw)*config.board.height);
  const height = Math.max(minHeight, Math.ceil(projectedHeight/projectedWidth*width*widthFraction+verticalPadding));
  return {height, halfW:projectedWidth/(2*widthFraction)};
}
export function applyDayCamera(camera, config, state, width, height, target) {
  const {halfW} = defaultLayout(config,width);
  camera.left=-halfW/state.zoom;camera.right=halfW/state.zoom;
  camera.top=halfW*height/width/state.zoom;camera.bottom=-camera.top;
  camera.updateProjectionMatrix();
  const horizontal=Math.cos(state.pitch)*DEFAULT_VIEW.radius;
  camera.position.set(target.x+Math.sin(state.yaw)*horizontal,
    target.y+Math.sin(state.pitch)*DEFAULT_VIEW.radius,target.z+Math.cos(state.yaw)*horizontal);
  camera.lookAt(target);camera.updateMatrixWorld();
}
export function numberBadgeWidth(number) {
  return String(number ?? '').length > 1 ? 44 : DEFAULT_VIEW.badgePixels;
}
export function placeNumberLabels(points,width,height,size=DEFAULT_VIEW.badgePixels) {
  const boxes=[],gap=6,step=size+gap;
  return points.map(({x,y,number})=>{
    const badgeWidth=numberBadgeWidth(number);
    const candidates=[{x,y}];
    for(let ring=1;ring<=points.length;ring++) {
      for(let dy=-ring;dy<=ring;dy++) for(let dx=-ring;dx<=ring;dx++) {
        if(Math.max(Math.abs(dx),Math.abs(dy))===ring)candidates.push({x:x+dx*step,y:y+dy*step});
      }
    }
    let chosen;
    for(const candidate of candidates) {
      const box={x:Math.max(4,Math.min(width-badgeWidth-4,candidate.x-badgeWidth/2)),
        y:Math.max(4,Math.min(height-size-4,candidate.y-size/2)),w:badgeWidth,h:size};
      if(!boxes.some(b=>box.x<b.x+b.w+gap&&box.x+badgeWidth+gap>b.x&&box.y<b.y+b.h+gap&&box.y+size+gap>b.y)) {chosen=box;break;}
    }
    // The bounded daily point set leaves room for every badge, including ranges.
    chosen ||= {x:4,y:4,w:badgeWidth,h:size};
    boxes.push(chosen);return chosen;
  });
}

// Exact Web Mercator pixel → board conversion, shared with the offline manifest.
export function boardPoint(point, config) {
  const size = 256 * 2 ** config.panel.zoom;
  const latitude = point.lat * Math.PI / 180;
  const pixel = [((point.lon + 180) / 360 * size - config.panel.origin[0]) * config.panel.scale,
    ((1 - Math.asinh(Math.tan(latitude)) / Math.PI) / 2 * size - config.panel.origin[1]) * config.panel.scale];
  return new THREE.Vector3((pixel[0] / config.width - .5) * config.board.width,
    config.board.surfaceY, (pixel[1] / config.height - .5) * config.board.height);
}

// Each map owns a rolling recovery budget. Time alone never unlocks a stopped map.
function contextRecoveryBudget() {
  let attempts=[],pending=false,locked=false;
  return {
    lost(){pending=true;},
    allow(manual=false) {
      if(manual){attempts=[];pending=false;locked=false;return true;}
      if(locked)return false;
      if(!pending)return true;
      const now=performance.now();
      attempts=attempts.filter(time=>now-time<10000);
      if(attempts.length>=3){locked=true;return false;}
      attempts.push(now);pending=false;return true;
    }
  };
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
  const summaryRecovery=contextRecoveryBudget();
  const summaryEnable=document.createElement('button');
  summaryEnable.type='button';summaryEnable.className='map-retry';summaryEnable.textContent='啟用 3D';summaryEnable.hidden=true;
  summaryEnable.setAttribute('aria-label','啟用互動 3D 地圖');
  document.querySelector('#rotation-toggle').parentElement.append(summaryEnable);
  let summary = null, summaryFrames = 0, summaryBuilds = 0, summaryRetry = 0;
  const summaryState = {id:'overview', visible:false, mode:'static',contextLostCount:0,rebuildCount:0};
  Object.defineProperties(summaryState, {
    initialized:{enumerable:true,get:()=>summary?.mode === 'webgl'},
    buttonsEnabled:{enumerable:true,get:()=>summary?.mode === 'webgl' && !document.querySelector('#rotation-toggle').hidden},
    running:{enumerable:true,get:()=>summary?.running || false},
    frames:{enumerable:true,get:()=>summaryFrames + (summary?.frames || 0)},
    contextCount:{enumerable:true,get:count}
  });
  const opening = {stage:summaryStage,live:false,dispose(reason) {
    clearTimeout(summaryRetry);summaryRetry=0;
    opening.live=false;
    summaryFrames += summary?.frames || 0; summary?.dispose?.(); summary=null;
    summaryState.mode=reason;
  },ensure(manual=false) {
    if (opening.live || document.hidden) return;
    if(!summaryRecovery.allow(manual)) {
      summaryState.mode='static';summaryEnable.hidden=false;return;
    }
    summaryEnable.hidden=true;
    acquire(opening);
    try {
      summary=createMap(places,{recoverSetup:true});
      if (summary.mode !== 'webgl') opening.live=false;
      else {if(summaryBuilds++)summaryState.rebuildCount++;}
      summaryState.mode=summary.mode;
    } catch {
      // createMap releases partially allocated resources before propagating errors.
      opening.live=false;summary=null;summaryState.mode='failed';
      document.querySelector('#map-fallback').hidden=false;
      document.querySelector('#rotation-toggle').hidden=true;
    }
  }};
  summaryEnable.addEventListener('click',()=>opening.ensure(true));
  controllers.push(opening); debug.maps.push(summaryState);
  // Capture also observes non-bubbling WebGL events; the home page never installs this.
  summaryStage.addEventListener('webglcontextlost',()=>{
    if(!opening.live||summaryRetry)return;
    summaryState.contextLostCount++;summaryState.mode='context-lost';summaryRecovery.lost();
    summaryRetry=setTimeout(()=>{
      opening.dispose('context-lost');
      if(summaryState.visible)opening.ensure();
    },200);
  },{capture:true});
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
    const state={id,initialized:false,initializing:false,running:false,frames:0,visible:false,mode:'static',zoom:DEFAULT_VIEW.zoom,yaw:DEFAULT_VIEW.yaw,pitch:DEFAULT_VIEW.pitch,contextLostCount:0,rebuildCount:0};
    const recovery=contextRecoveryBudget();
    Object.defineProperty(state,'contextCount',{enumerable:true,get:count});
    Object.defineProperty(state,'buttonsEnabled',{enumerable:true,get:()=>controls.every(button=>!button.disabled)});
    debug.maps.push(state);
    let renderer=null,scene=null,camera=null,group=null,texture=null,canvas=null;
    let entries=[],frame=0,dirty=true,generation=0,active=false,failed=false,events=null,retry=0,builds=0;
    const controller={stage,live:false,dispose,ensure}; controllers.push(controller);
    enable.hidden=false;
    function updateButtons() {
      for (const button of controls) button.disabled=state.mode!=='webgl';
      enable.hidden=state.initialized;enable.disabled=state.initializing;
    }
    updateButtons();
    function dispose(reason='static') {
      generation++;clearTimeout(retry);retry=0;cancelAnimationFrame(frame);frame=0;events?.abort();events=null;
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
      const w=stage.clientWidth;
      const {height}=defaultLayout(config,w);
      if(stage.style.height!==`${height}px`) {
        stage.style.height=`${height}px`;
        stage.style.setProperty('--map-height',`${height}px`);
        renderer.setSize(w,stage.clientHeight,false);
      }
      const h=stage.clientHeight;
      // At high zoom, centre the verified city cluster, rather than the empty regional midpoint.
      const city=config.points.filter(p=>id!=='2'||p.id!=='qibao').map(p=>boardPoint(p,config));
      const target=city.reduce((sum,p)=>sum.add(p),new THREE.Vector3()).multiplyScalar(1/city.length);
      target.multiplyScalar(Math.min(1,(state.zoom-1)/1.4));target.y=config.board.surfaceY;
      applyDayCamera(camera,config,state,w,h,target);
    }
    function draw() {
      view();group.updateMatrixWorld();labels.hidden=false;
      const occupied=[],w=stage.clientWidth,h=stage.clientHeight;
      const numbered=entries.filter(e=>e.number);
      const projected=numbered.map(e=>({...projectLabel(e.point,group,camera,w,h),number:e.timelineNumber}));
      const boxes=placeNumberLabels(projected,w,h);
      numbered.forEach((entry,index)=>{
        const p=projected[index],box=boxes[index],x=box.x+box.w/2,y=box.y+box.h/2;
        const onScreen=p.depth>=-1&&p.depth<=1&&p.x>=0&&p.x<=w&&p.y>=0&&p.y<=h;
        entry.element.hidden=!onScreen;entry.leader.hidden=!onScreen;
        entry.element.style.left=`${x}px`;entry.element.style.top=`${y}px`;
        entry.leader.style.left=`${p.x}px`;entry.leader.style.top=`${p.y}px`;
        entry.leader.style.width=`${Math.hypot(x-p.x,y-p.y)}px`;
        entry.leader.style.transform=`rotate(${Math.atan2(y-p.y,x-p.x)}rad)`;
        if(onScreen)occupied.push(box);
        entry.box=box;
      });
      // Allocate number badges first; optional names and route labels never hide a number.
      for(const entry of entries) {
        const el=entry.number?entry.name:entry.element;
        const show=!entry.number || (!entry.element.hidden && (state.zoom>=1.8||entry.selected));
        el.hidden=!show;if(!show)continue;
        const p=entry.number?{x:entry.box.x+entry.box.w/2,y:entry.box.y}:projectLabel(entry.point,group,camera,w,h);
        const ew=el.offsetWidth||70,eh=el.offsetHeight||26;
        let chosen=null;
        for(const dy of [-8,-44,36,-80,72])for(const dx of [0,-80,80]) {
          if(chosen)break;
          const box={x:Math.max(4,Math.min(w-ew-4,p.x+dx-ew/2)),y:p.y+dy-eh,w:ew,h:eh};
          if(box.y>=4&&box.y+eh<=h-4&&!occupied.some(b=>box.x<b.x+b.w+4&&box.x+ew+4>b.x&&box.y<b.y+b.h+4&&box.y+eh+4>b.y))chosen=box;
        }
        el.style.visibility=chosen?'visible':'hidden';
        if(chosen){el.style.left=`${chosen.x+ew/2}px`;el.style.top=`${chosen.y+eh}px`;occupied.push(chosen);}
      }
      renderer.render(scene,camera);fallback.hidden=true;state.frames++;
      if(state.mode!=='webgl') {
        state.mode='webgl';if(builds++)state.rebuildCount++;
        labels.removeAttribute('aria-hidden');updateButtons();
      }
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
      const board=new THREE.Mesh(new THREE.BoxGeometry(width,DEFAULT_VIEW.thickness,height),new THREE.MeshLambertMaterial({color:0xb49b70}));
      board.position.y=top-DEFAULT_VIEW.thickness/2-.01;group.add(board);
      const surface=new THREE.Mesh(new THREE.PlaneGeometry(width,height),new THREE.MeshBasicMaterial({map:texture}));
      surface.rotation.x=-Math.PI/2;surface.position.y=top;group.add(surface);
      const accent=new THREE.Color(config.color), pinMaterial=new THREE.MeshLambertMaterial({color:accent});
      const points=new Map();
      config.points.forEach(point => {
        const position=boardPoint(point,config);points.set(point.id,position);
        if(point.showNumber===false) {
          const dot=new THREE.Mesh(new THREE.SphereGeometry(.09,12,8),pinMaterial);
          dot.position.copy(position);dot.position.y+=.1;group.add(dot);
          label(point.name,dot.position.clone());
          return;
        }
        const stem=new THREE.Mesh(new THREE.CylinderGeometry(.055,.08,DEFAULT_VIEW.stemHeight,8),pinMaterial);
        stem.position.copy(position);stem.position.y+=DEFAULT_VIEW.stemHeight/2;group.add(stem);
        const head=new THREE.Mesh(new THREE.SphereGeometry(DEFAULT_VIEW.headRadius,12,8),pinMaterial);
        head.position.copy(position);head.position.y+=DEFAULT_VIEW.stemHeight;group.add(head);
        // Screen-sized pin heads keep their numbers readable even at phone width.
        const element=document.createElement('button');element.type='button';element.className='day-map-number';
        const numberText=point.number ?? '轉乘';
        element.textContent=point.number ?? '↔';element.style.width=`${numberBadgeWidth(point.number)}px`;
        if(numberBadgeWidth(point.number)>DEFAULT_VIEW.badgePixels)element.classList.add('is-wide');
        element.setAttribute('aria-label',`${numberText} ${point.name} ${point.subtitle||''}`.trim());
        element.setAttribute('aria-expanded','false');
        const name=document.createElement('span');name.className='day-map-pin-label';name.textContent=`${numberText}　${point.name}`;
        if(point.subtitle){const sub=document.createElement('small');sub.textContent=point.subtitle;name.append(sub);}
        const leader=document.createElement('span');leader.className='day-map-label-leader';
        labels.append(leader,element,name);
        const entry={element,name,leader,number:true,timelineNumber:point.number,selected:false,point:position.clone().add(new THREE.Vector3(0,DEFAULT_VIEW.badgeHeight,0))};
        entries.push(entry);
        element.addEventListener('click',()=>{entry.selected=!entry.selected;element.setAttribute('aria-expanded',String(entry.selected));schedule();},{signal:events.signal});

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
    function ensure(manual=false) {
      if (controller.live||failed||!state.visible||document.hidden||(reduced.matches&&!active)) return;
      if(!recovery.allow(manual)){state.mode='static';updateButtons();return;}
      acquire(controller);state.initializing=true;state.mode='loading';updateButtons();
      try {
      const token=++generation;canvas=document.createElement('canvas');
      canvas.tabIndex=0;canvas.setAttribute('role','img');canvas.setAttribute('aria-label',`12/${Number(id)+3} 立體路線地圖`);
      renderer=createRenderer(canvas,2);
      if (!renderer) {failed=true;dispose('unavailable');return;}
      scene=new THREE.Scene();group=new THREE.Group();scene.add(group);
      scene.add(new THREE.HemisphereLight(0xfff6dc,0x806b50,2));
      const light=new THREE.DirectionalLight(0xffffff,2);light.position.set(-8,14,5);scene.add(light);
      camera=new THREE.OrthographicCamera(-10,10,10,-10,DEFAULT_VIEW.near,DEFAULT_VIEW.far);
      renderer.setSize(stage.clientWidth,stage.clientHeight,false);stage.prepend(canvas);
      events=new AbortController();
      bindGestures(events.signal);
      canvas.addEventListener('webglcontextlost',event=>{
        event.preventDefault();state.contextLostCount++;recovery.lost();dispose('context-lost');
        // A reclaimed GPU context is transient. Visibility return also calls ensure().
        retry=setTimeout(()=>{retry=0;ensure();},200);
      },{signal:events.signal});
      new THREE.TextureLoader().load(new URL(`../${config.image}`,import.meta.url).href, loaded=>{
        if (token!==generation) {loaded.dispose();return;}
        try {
          build(loaded);state.initializing=false;state.initialized=true;
          // First successful visible frame enables controls; hidden tabs never draw.
          schedule();
        }
        catch {failed=true;dispose('failed');}
      },undefined,()=>{if(token===generation){failed=true;dispose('failed');}});
      } catch {failed=true;dispose('failed');}
    }
    function zoom(factor) {state.zoom=Math.max(1,Math.min(6,state.zoom*factor));schedule();}
    function bindGestures(signal) {
      let pointer=null,startX=0,startY=0,startYaw=0,startPitch=0,pinch=0,pinchZoom=1;
      canvas.addEventListener('keydown',event=>{
        if(!['ArrowLeft','ArrowRight','+','-','Home'].includes(event.key))return;
        event.preventDefault();
        if(event.key==='ArrowLeft')state.yaw-=Math.PI/12;
        if(event.key==='ArrowRight')state.yaw+=Math.PI/12;
        if(event.key==='+')zoom(1.45);
        if(event.key==='-')zoom(1/1.45);
        if(event.key==='Home'){state.zoom=DEFAULT_VIEW.zoom;state.yaw=DEFAULT_VIEW.yaw;state.pitch=DEFAULT_VIEW.pitch;}
        schedule();
      },{signal});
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
      if(action==='enable'){active=true;failed=false;ensure(true);}
      if(action==='zoom-in')zoom(1.45);
      if(action==='zoom-out')zoom(1/1.45);
      if(action==='rotate-left'){state.yaw-=Math.PI/12;schedule();}
      if(action==='rotate-right'){state.yaw+=Math.PI/12;schedule();}
      if(action==='reset'){state.zoom=DEFAULT_VIEW.zoom;state.yaw=DEFAULT_VIEW.yaw;state.pitch=DEFAULT_VIEW.pitch;schedule();}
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
