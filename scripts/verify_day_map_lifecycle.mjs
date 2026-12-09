#!/usr/bin/env node
// Offline behavioral checks. Run: node --experimental-vm-modules scripts/verify_day_map_lifecycle.mjs
// Real application modules and vendored Three geometry/cameras; only browser/GPU boundaries are mocked.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import vm from 'node:vm';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import * as THREE from '../vendor/three/three.module.min.js';

// Keep the documented plain-node command runnable on Node versions that gate VM modules.
if (!vm.SourceTextModule) {
  const result = spawnSync(process.execPath, ['--experimental-vm-modules', fileURLToPath(import.meta.url)], {stdio:'inherit'});
  if (result.error) throw result.error;
  process.exit(result.status ?? 1);
}
const root = new URL('../', import.meta.url);
const manifest = JSON.parse(await fs.readFile(new URL('assets/maps/manifest.json',root),'utf8'));
const {places} = JSON.parse(await fs.readFile(new URL('assets/map-places.json',root),'utf8'));
let checks = 0;
function check(name, fn) { fn(); checks++; console.log(`PASS ${name}`); }
class Events {
  listeners = new Map();
  addEventListener(type, fn, options={}) {
    const list=this.listeners.get(type)||[];list.push(fn);this.listeners.set(type,list);
    options.signal?.addEventListener('abort',()=>this.removeEventListener(type,fn));
  }
  removeEventListener(type,fn) {this.listeners.set(type,(this.listeners.get(type)||[]).filter(item=>item!==fn));}
  dispatchEvent(event) {
    event.target ||= this;event.preventDefault ||= ()=>{event.defaultPrevented=true;};
    for (const fn of [...(this.listeners.get(event.type)||[])]) fn(event);
    return !event.defaultPrevented;
  }
}
class Element extends Events {
  constructor(tag='div', attrs={}) {
    super();this.tagName=tag.toUpperCase();this.children=[];this.dataset={};this.attributes={};this.hidden=false;this.disabled=false;
    this.style={setProperty(name,value){this[name]=value;}};this._width=375;this._height=320;this.top=0;
    this.classList={contains:name=>this.className.split(' ').includes(name),add:name=>{if(!this.classList.contains(name))this.className+=` ${name}`;},remove:name=>{this.className=this.className.split(' ').filter(n=>n!==name).join(' ');},toggle:(name,force)=>{const enable=force??!this.classList.contains(name);this.classList[enable?'add':'remove'](name);return enable;}};
    this.className='';for(const [name,value] of Object.entries(attrs))this.setAttribute(name,value);
  }
  get clientWidth(){return this._width;} get clientHeight(){return parseFloat(this.style.height)||this._height;}
  get offsetWidth(){return this.className==='day-map-number'?32:70;} get offsetHeight(){return 26;}
  setAttribute(name,value){this.attributes[name]=String(value);if(name==='class')this.className=String(value);if(name==='id')this.id=value;if(name==='disabled')this.disabled=true;if(name.startsWith('data-'))this.dataset[name.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=value;}
  getAttribute(name){return this.attributes[name]??null;} removeAttribute(name){delete this.attributes[name];}
  append(...children){for(const child of children){child.parentElement=this;this.children.push(child);}}
  prepend(child){child.parentElement=this;this.children.unshift(child);}
  remove(){if(this.parentElement)this.parentElement.children=this.parentElement.children.filter(c=>c!==this);this.parentElement=null;}
  replaceChildren(...children){for(const c of this.children)c.parentElement=null;this.children=[];this.append(...children);}
  matches(selector){return selector.split(',').some(part=>{const s=part.trim();if(s.startsWith('#'))return this.id===s.slice(1);if(s.startsWith('.'))return this.classList.contains(s.slice(1));const m=s.match(/^(\w+)?\[([^=\]]+)(?:="([^"]*)")?\]$/);if(m)return (!m[1]||this.tagName===m[1].toUpperCase())&&this.getAttribute(m[2])!==null&&(m[3]===undefined||this.getAttribute(m[2])===m[3]);return this.tagName===s.toUpperCase();});}
  querySelectorAll(selector){return this.children.flatMap(c=>[...(c.matches(selector)?[c]:[]),...c.querySelectorAll(selector)]);}
  querySelector(selector){return this.querySelectorAll(selector)[0]||null;}
  closest(selector){return this.matches(selector)?this:this.parentElement?.closest(selector)||null;}
  getBoundingClientRect(){return {top:this.top,bottom:this.top+this.clientHeight,width:this.clientWidth,height:this.clientHeight};}
  click(){if(this.disabled)return;const e={type:'click',target:this};for(let p=this;p;p=p.parentElement)p.dispatchEvent(e);}
  focus(){this.focused=true;} showModal(){this.open=true;} close(){this.open=false;this.dispatchEvent({type:'close'});}
  cloneNode(deep=false){const el=new Element(this.tagName,this.attributes);Object.assign(el,{className:this.className,width:this.width,height:this.height,src:this.src});if(deep)el.append(...this.children.map(c=>c.cloneNode(true)));return el;}
  setPointerCapture(){}
}
function harness(options={}) {
  const document=new Element('document');document.hidden=false;document.createElement=tag=>new Element(tag);document.body=new Element('body',{class:options.memoir?'':'itinerary-page'});document.append(document.body);
  const append=(parent,tag,attrs)=>{const e=new Element(tag,attrs);parent.append(e);return e;};
  const stage=append(document.body,'div',{id:'map-stage'}),fallback=append(stage,'img',{id:'map-fallback'}),labels=append(stage,'div',{id:'map-labels'}),toggle=append(document.body,'button',{id:'rotation-toggle'});toggle.hidden=true;
  append(document.body,'div',{id:'map-place-list'});
  const figures=Object.keys(manifest.interactive).map(id=>{
    const figure=append(document.body,'figure',{'data-day-map':id,class:'day-map'});
    append(figure,'figcaption',{});
    const viewport=append(figure,'div',{class:'day-map-viewport'});viewport.top=Number(id)*500;
    append(viewport,'img',{class:'day-map-fallback'});append(viewport,'div',{class:'day-map-labels'});
    const staticCanvas=append(figure,'div',{class:'day-map-canvas'});const img=append(staticCanvas,'img',{});img.width=1600;img.height=1000;
    for(const action of ['enable','zoom-in','zoom-out','reset','rotate-left','rotate-right']){const button=append(figure,'button',{'data-map-action':action});button.disabled=action!=='enable';}
    append(figure,'button',{class:'day-map-open','aria-label':'放大靜態圖'});return figure;
  });
  const photo=append(document.body,'button',{class:'photo-print'});append(photo,'img',{});
  const lightbox=append(document.body,'dialog',{id:'photo-lightbox'});append(lightbox,'div',{class:'lightbox-image'});append(lightbox,'button',{class:'lightbox-close'});
  const reduced=new Events();reduced.matches=!!options.reduced;
  const intersections=[],resizes=[],frames=new Map(),timers=new Map(),textures=[],canvases=[],resources=new Set();let next=0,activeGPU=0,peakGPU=0,disposedRenderers=0,now=100;
  const controls={throwShape:false,throwRenderer:false,throwRender:false,textureError:false,manifestFail:false};Object.assign(controls,options);
  class IntersectionObserver {constructor(fn){this.fn=fn;this.targets=new Set();intersections.push(this);}observe(el){this.targets.add(el);}disconnect(){this.targets.clear();}}
  class ResizeObserver {constructor(fn){this.fn=fn;this.targets=new Set();resizes.push(this);}observe(el){this.targets.add(el);}disconnect(){this.targets.clear();}}
  class WebGLRenderer {
    constructor({canvas}){if(controls.throwRenderer)throw Error('injected renderer construction failure');this.domElement=canvas;this.capabilities={getMaxAnisotropy:()=>4};this.info={render:{triangles:100}};this.released=false;activeGPU++;peakGPU=Math.max(peakGPU,activeGPU);canvas.release=()=>this.forceContextLoss();}
    setPixelRatio(){}setClearColor(){}setSize(){if(controls.throwSetSize)throw Error('injected final setup resize failure');}dispose(){disposedRenderers++;}
    render(){if(controls.throwRender)throw Error('injected first render failure');}
    forceContextLoss(){if(!this.released){this.released=true;activeGPU--;}}
  }
  const baseCreate=document.createElement;document.createElement=tag=>{const el=baseCreate(tag);if(tag==='canvas'){canvases.push(el);el.getContext=()=>({getExtension:()=>({loseContext:()=>el.release?.()})});}return el;};
  class TextureLoader {load(url,onLoad,progress,onError){textures.push(()=>controls.textureError?onError():onLoad(new THREE.Texture()));}}
  class Shape extends THREE.Shape {constructor(...args){if(controls.throwShape)throw Error('injected createMap scene failure');super(...args);}}
  class AbortController {constructor(){this.signal=new Events();}abort(){this.signal.dispatchEvent({type:'abort'});}}
  const window={ResizeObserver};
  const context=vm.createContext({console,URL,Math,Map,Set,Object,Array,String,Number,Error,performance:{now:()=>now},document,window,innerHeight:800,devicePixelRatio:2,AbortController,IntersectionObserver,ResizeObserver,matchMedia:()=>reduced,
    fetch:async url=>{if(options.slowFetch)return new Promise(()=>{});if(controls.manifestFail)throw Error('injected fetch failure');return {ok:true,json:async()=>String(url).includes('manifest')?manifest:String(url).includes('map-places')?{places}:{}};},
    requestAnimationFrame:fn=>{const id=++next;frames.set(id,fn);return id;},cancelAnimationFrame:id=>frames.delete(id),setTimeout:(fn,delay=0)=>{const id=++next;timers.set(id,{fn,due:now+delay});return id;},clearTimeout:id=>timers.delete(id)});
  const exported={...THREE,WebGLRenderer,TextureLoader,Shape};
  // Track real Three resources without replacing their geometry/material behavior.
  for(const [name,Type] of Object.entries(THREE))if(/(?:Geometry|Material)$/.test(name)&&typeof Type==='function') {
    exported[name]=class extends Type {constructor(...args){super(...args);resources.add(this);this.addEventListener('dispose',()=>resources.delete(this));}};
  }
  const three=new vm.SyntheticModule(Object.keys(exported),function(){for(const [name,value]of Object.entries(exported))this.setExport(name,value);},{context});
  const modules=new Map();
  async function module(path){if(modules.has(path))return modules.get(path);const url=new URL(path,root);const m=new vm.SourceTextModule(await fs.readFile(url,'utf8'),{context,identifier:url.href,initializeImportMeta:meta=>{meta.url=url.href;},importModuleDynamically:async(specifier,ref)=>{const target=await module(fileURLToPath(new URL(specifier,ref.identifier)).slice(fileURLToPath(root).length));if(target.status!=='evaluated')await target.evaluate();return target;}});modules.set(path,m);await m.link(async(specifier,ref)=>specifier.includes('three.module')?three:module(fileURLToPath(new URL(specifier,ref.identifier)).slice(fileURLToPath(root).length)));return m;}
  return {document,window,figures,stage,fallback,labels,toggle,photo,lightbox,controls,reduced,frames,timers,textures,
    get activeGPU(){return activeGPU;},get peakGPU(){return peakGPU;},
    get activeResources(){return resources.size;},get disposedRenderers(){return disposedRenderers;},
    get observerTargets(){return [...intersections,...resizes].reduce((sum,observer)=>sum+observer.targets.size,0);},
    get subscribedListeners(){return [document,reduced,toggle,...canvases].reduce((sum,target)=>sum+[...target.listeners.values()].reduce((n,list)=>n+list.length,0),0);},
    async load(path){const m=await module(path);await m.evaluate();return m.namespace;},
    visible(el,value=true){for(const observer of [...intersections])if(observer.targets.has(el))observer.fn([{target:el,isIntersecting:value}]);},
    visibility(hidden){document.hidden=hidden;document.dispatchEvent({type:'visibilitychange'});},
    flushTextures(){for(const fn of textures.splice(0))fn();},
    advance(ms){assert.ok(ms>=0);now+=ms;},
    flushTimers(){const pending=[...timers.entries()].sort((a,b)=>a[1].due-b[1].due);for(const [id,{fn,due}] of pending){if(!timers.delete(id))continue;now=Math.max(now,due);fn();}},
    frame(){const pending=[...frames.values()];frames.clear();for(const fn of pending)fn(116);},
    state(id){return window.__dayMaps.maps.find(m=>m.id===id);},
    viewport(id){return figures.find(f=>f.dataset.dayMap===id).querySelector('.day-map-viewport');}
  };
}
async function initialized(options={}){const h=harness(options);const module=await h.load('assets/day-map.js');await module.initializeDayMaps(places);return h;}
function assertObservableFields(target,id) {
  const state=target.state(id);
  const common=['id','visible','mode','contextLostCount','rebuildCount','initialized','buttonsEnabled','running','frames','contextCount'];
  for(const key of [...common,...(id==='overview'?[]:['initializing','zoom','yaw','pitch'])]) {
    assert.ok(Object.keys(state).includes(key),`${id}: observable field ${key} retained`);
    assert.notEqual(state[key],undefined,`${id}: observable field ${key} readable`);
  }
  assert.equal(state.contextCount,target.window.__dayMaps.liveContexts);
}
const h=await initialized();
check('overview and daily maps retain every existing observable debug field',()=>{
  for(const id of ['overview','1','2','3'])assertObservableFields(h,id);
  assert.equal(h.window.__dayMaps.peakContexts,0);assert.equal(h.window.__dayMaps.liveContexts,0);
});
check('day controls disabled before successful initialization',()=>{for(const id of ['1','2','3'])assert.equal(h.state(id).buttonsEnabled,false);});
h.visible(h.viewport('1'));h.flushTextures();h.frame();
check('successful first render enables controls and hides fallback',()=>{assert.equal(h.state('1').mode,'webgl');assert.equal(h.state('1').buttonsEnabled,true);assert.equal(h.viewport('1').querySelector('.day-map-fallback').hidden,true);});
const idle=h.state('1').frames;for(let i=0;i<5;i++)h.frame();
check('visible idle day map schedules no continuous redraws',()=>assert.equal(h.state('1').frames,idle));
check('all numbered markers have visible focusable buttons',()=>{const badges=h.viewport('1').querySelectorAll('.day-map-number');assert.equal(badges.length,manifest.interactive['1'].points.length);badges.forEach((badge,index)=>{assert.equal(badge.tagName,'BUTTON');assert.equal(badge.hidden,false);assert.equal(badge.textContent,String(manifest.interactive['1'].points[index].number ?? '↔'));});});
h.viewport('1').querySelector('canvas').dispatchEvent({type:'webglcontextlost'});
check('context lost releases quota, disables controls and shows fallback',()=>{assert.equal(h.state('1').contextLostCount,1);assert.equal(h.state('1').initialized,false);assert.equal(h.state('1').buttonsEnabled,false);assert.equal(h.window.__dayMaps.liveContexts,0);assert.equal(h.activeGPU,0);assert.equal(h.viewport('1').querySelector('.day-map-fallback').hidden,false);});
h.flushTimers();h.flushTextures();h.frame();
check('visible context loss automatically rebuilds without user action',()=>{assert.equal(h.state('1').mode,'webgl');assert.equal(h.state('1').rebuildCount,1);assert.equal(h.state('1').buttonsEnabled,true);});
h.visibility(true);h.viewport('1').querySelector('canvas').dispatchEvent({type:'webglcontextlost'});h.flushTimers();
check('hidden document does not rebuild context',()=>assert.equal(h.window.__dayMaps.liveContexts,0));
h.visibility(false);h.flushTextures();h.frame();
check('visibility return rebuilds previously visible map',()=>{assert.equal(h.state('1').contextLostCount,2);assert.equal(h.state('1').rebuildCount,2);assert.equal(h.state('1').mode,'webgl');});
h.visible(h.viewport('2'));h.flushTextures();h.frame();
check('day two renders each timeline badge once and retains three unnumbered place labels',()=>{
  const stage=h.viewport('2');
  assert.deepEqual(stage.querySelectorAll('.day-map-number').map(el=>el.textContent),['2–4','5','6–7','8']);
  const labels=stage.querySelectorAll('.day-map-pin-label');
  for(const name of ['建國中路','瑞金路','外灘']) {
    const label=labels.find(el=>el.textContent===name);assert.ok(label,`${name} unnumbered label`);assert.equal(label.hidden,false);
  }
});
h.visible(h.viewport('3'));h.flushTextures();h.frame();h.visible(h.stage);h.frame();
check('three daily maps and overview share maximum two live contexts',()=>{assert.ok(h.window.__dayMaps.liveContexts<=2);assert.ok(h.window.__dayMaps.peakContexts<=2);assert.ok(h.peakGPU<=2);assert.equal(h.activeGPU,h.window.__dayMaps.liveContexts);});
const evicted=h.window.__dayMaps.maps.find(state=>state.id!=='overview'&&state.mode==='evicted');assert.ok(evicted);h.visible(h.viewport(evicted.id));h.flushTextures();h.frame();
check('evicted map rebuilds on re-entry and preserves context budget',()=>{assert.equal(evicted.mode,'webgl');assert.ok(evicted.rebuildCount>=1);assert.ok(h.activeGPU<=2);});
const controlled=h.state(evicted.id),figure=h.figures.find(f=>f.dataset.dayMap===evicted.id);
const initialView={yaw:controlled.yaw,pitch:controlled.pitch,zoom:controlled.zoom};
figure.querySelector('[data-map-action="rotate-left"]').click();figure.querySelector('[data-map-action="zoom-in"]').click();h.frame();
check('keyboard-accessible rotation and zoom buttons change the live camera state',()=>{assert.ok(controlled.yaw<initialView.yaw);assert.ok(controlled.zoom>initialView.zoom);});
figure.querySelector('[data-map-action="reset"]').click();h.frame();
check('reset returns to shared new default view',()=>{assert.equal(controlled.yaw,initialView.yaw);assert.equal(controlled.pitch,initialView.pitch);assert.equal(controlled.zoom,initialView.zoom);});
const pending=await initialized();pending.visible(pending.viewport('1'));pending.visible(pending.viewport('2'));pending.visible(pending.viewport('3'));pending.flushTextures();pending.frame();
check('late texture callback cannot resurrect an evicted loading map',()=>{assert.equal(pending.state('2').mode,'evicted');assert.equal(pending.state('2').initialized,false);assert.equal(pending.state('2').buttonsEnabled,false);assert.equal(pending.viewport('2').querySelectorAll('canvas').length,0);assert.equal(pending.activeGPU,2);});
const lateFailure=await initialized({throwSetSize:true});
const baselineObservers=lateFailure.observerTargets,baselineListeners=lateFailure.subscribedListeners;
lateFailure.visible(lateFailure.stage);
check('final overview setup resize exception releases observers, listeners, GPU and Three resources',()=>{assert.equal(lateFailure.state('overview').mode,'failed');assert.equal(lateFailure.window.__dayMaps.liveContexts,0);assert.equal(lateFailure.activeGPU,0);assert.equal(lateFailure.activeResources,0);assert.equal(lateFailure.disposedRenderers,1);assert.equal(lateFailure.observerTargets,baselineObservers);assert.equal(lateFailure.subscribedListeners,baselineListeners);assert.equal(lateFailure.frames.size,0);assert.equal(lateFailure.stage.querySelectorAll('canvas').length,0);assert.equal(lateFailure.labels.children.length,0);assert.equal(lateFailure.fallback.hidden,false);});
lateFailure.controls.throwSetSize=false;lateFailure.visible(lateFailure.stage);lateFailure.visible(lateFailure.stage);lateFailure.frame();
check('overview recovers cleanly after a final setup exception',()=>{assert.equal(lateFailure.state('overview').mode,'webgl');assert.equal(lateFailure.activeGPU,1);assert.equal(lateFailure.observerTargets,baselineObservers+2);assert.ok(lateFailure.activeResources>0);});
const lostOverview=await initialized();lostOverview.visible(lostOverview.stage);lostOverview.visible(lostOverview.stage);lostOverview.frame();
// Mock Events has no capture propagation: explicitly deliver the same non-bubbling
// event to its real stage capture handler and real canvas target handler.
function loseOverview(target){const canvas=target.stage.querySelector('canvas');const event={type:'webglcontextlost',target:canvas};target.stage.dispatchEvent(event);canvas.dispatchEvent(event);return event;}
const lostEvent=loseOverview(lostOverview);
check('overview canvas loss pauses rendering and capture handler records loss',()=>{assert.equal(lostEvent.defaultPrevented,true);assert.equal(lostOverview.state('overview').contextLostCount,1);assert.equal(lostOverview.window.__mapDebug.mode,'static');assert.equal(lostOverview.window.__mapDebug.running,false);assert.equal(lostOverview.fallback.hidden,false);assert.equal(lostOverview.toggle.hidden,true);});
lostOverview.flushTimers();lostOverview.visible(lostOverview.stage);lostOverview.frame();
check('overview context loss timer rebuilds within shared budget',()=>{assert.equal(lostOverview.state('overview').contextLostCount,1);assert.equal(lostOverview.state('overview').rebuildCount,1);assert.equal(lostOverview.state('overview').mode,'webgl');assert.equal(lostOverview.window.__mapDebug.mode,'webgl');assert.equal(lostOverview.activeGPU,1);assert.equal(lostOverview.window.__dayMaps.liveContexts,1);assert.ok(lostOverview.peakGPU<=2);});
lostOverview.visibility(true);loseOverview(lostOverview);lostOverview.flushTimers();
check('hidden overview loss releases GPU until visibility return',()=>{assert.equal(lostOverview.state('overview').contextLostCount,2);assert.equal(lostOverview.activeGPU,0);assert.equal(lostOverview.window.__dayMaps.liveContexts,0);});
lostOverview.visibility(false);lostOverview.visible(lostOverview.stage);lostOverview.frame();
check('overview visibility return rebuilds and updates observable counters',()=>{assert.equal(lostOverview.state('overview').rebuildCount,2);assert.equal(lostOverview.state('overview').mode,'webgl');assert.equal(lostOverview.state('overview').initialized,true);assert.equal(lostOverview.state('overview').buttonsEnabled,true);});
function recoverLoss(target,id) {
  if(id==='overview')loseOverview(target);
  else target.viewport(id).querySelector('canvas').dispatchEvent({type:'webglcontextlost'});
  target.flushTimers();target.flushTextures();target.frame();
}
function enableButton(target,id) {
  return id==='overview'?target.toggle.parentElement.children.find(el=>el.tagName==='BUTTON'&&el.textContent==='啟用 3D'):
    target.figures.find(f=>f.dataset.dayMap===id).querySelector('[data-map-action="enable"]');
}
for(const id of ['1','overview']) {
  const limited=await initialized(),stage=id==='overview'?limited.stage:limited.viewport(id);
  limited.visible(stage);limited.visible(stage);limited.flushTextures();limited.frame();
  for(let i=0;i<3;i++)recoverLoss(limited,id);
  check(`${id}: permits exactly three automatic context-loss rebuilds in ten seconds`,()=>{
    assert.equal(limited.state(id).rebuildCount,3);assert.equal(limited.state(id).mode,'webgl');
  });
  recoverLoss(limited,id);
  check(`${id}: fourth recovery stays static with manual enable and releases GPU`,()=>{
    assertObservableFields(limited,id);
    assert.equal(limited.state(id).rebuildCount,3);assert.equal(limited.state(id).contextLostCount,4);
    assert.equal(limited.state(id).mode,'static');assert.equal(limited.state(id).initialized,false);
    assert.equal(limited.state(id).buttonsEnabled,false);assert.equal(limited.activeGPU,0);
    assert.equal(enableButton(limited,id).hidden,false);assert.equal(enableButton(limited,id).disabled,false);
    assert.equal((id==='overview'?limited.fallback:stage.querySelector('.day-map-fallback')).hidden,false);
    assert.equal(limited.timers.size,0);
  });
  limited.advance(20000);limited.visible(stage,false);limited.visible(stage);
  limited.visibility(true);limited.visibility(false);limited.flushTimers();limited.flushTextures();limited.frame();
  check(`${id}: elapsed time, intersection and visibility cannot bypass manual lock`,()=>{
    assert.equal(limited.state(id).rebuildCount,3);assert.equal(limited.state(id).mode,'static');assert.equal(limited.activeGPU,0);
  });
  limited.visible(limited.viewport('2'));limited.flushTextures();limited.frame();recoverLoss(limited,'2');
  check(`${id}: another map has an independent recovery budget`,()=>{
    assert.equal(limited.state('2').rebuildCount,1);assert.equal(limited.state('2').mode,'webgl');
    assert.equal(limited.state(id).mode,'static');
  });
  enableButton(limited,id).click();limited.flushTextures();limited.frame();
  check(`${id}: explicit enable restores WebGL and hides retry button`,()=>{
    assert.equal(limited.state(id).rebuildCount,4);assert.equal(limited.state(id).mode,'webgl');assert.equal(enableButton(limited,id).hidden,true);
  });
  for(let i=0;i<4;i++)recoverLoss(limited,id);
  check(`${id}: manual retry starts a fresh three-attempt budget`,()=>{
    assert.equal(limited.state(id).rebuildCount,7);assert.equal(limited.state(id).mode,'static');
    assert.ok(limited.window.__dayMaps.peakContexts<=2);assert.ok(limited.peakGPU<=2);
  });
  const sliding=await initialized(),slidingStage=id==='overview'?sliding.stage:sliding.viewport(id);
  sliding.visible(slidingStage);sliding.visible(slidingStage);sliding.flushTextures();sliding.frame();
  recoverLoss(sliding,id);sliding.advance(3800);recoverLoss(sliding,id);sliding.advance(3800);recoverLoss(sliding,id);
  sliding.advance(1800);recoverLoss(sliding,id);
  check(`${id}: attempt exactly ten seconds old expires from rolling budget`,()=>{
    assert.equal(sliding.state(id).rebuildCount,4);assert.equal(sliding.state(id).mode,'webgl');
  });
  recoverLoss(sliding,id);
  check(`${id}: sliding window retains the three more recent attempts`,()=>{
    assert.equal(sliding.state(id).rebuildCount,4);assert.equal(sliding.state(id).mode,'static');
  });
}
const bad=await initialized({throwShape:true});bad.visible(bad.stage);
check('createMap exception releases actual GPU and logical quota',()=>{assert.equal(bad.window.__dayMaps.liveContexts,0);assert.equal(bad.activeGPU,0);assert.equal(bad.fallback.hidden,false);assert.equal(bad.toggle.hidden,true);});
bad.controls.throwShape=false;bad.visible(bad.viewport('1'));bad.flushTextures();bad.frame();
check('createMap exception does not starve later daily map',()=>assert.equal(bad.state('1').mode,'webgl'));
for(const [failure,label]of [['throwRenderer','renderer construction'],['throwRender','first render'],['textureError','texture load']]){
  const broken=await initialized({[failure]:true});broken.visible(broken.viewport('1'));broken.flushTextures();broken.frame();
  check(`${label} failure keeps fallback and disabled controls without context leak`,()=>{assert.equal(broken.state('1').initialized,false);assert.equal(broken.state('1').buttonsEnabled,false);assert.equal(broken.window.__dayMaps.liveContexts,0);assert.equal(broken.activeGPU,0);assert.equal(broken.viewport('1').querySelector('.day-map-fallback').hidden,false);});
}
const failed=await initialized({manifestFail:true});
check('manifest fetch failure leaves static maps and disabled controls',()=>{assert.equal(failed.window.__dayMaps.maps.length,1);for(const figure of failed.figures){assert.equal(figure.querySelector('.day-map-fallback').hidden,false);for(const button of figure.querySelectorAll('[data-map-action]'))if(button.dataset.mapAction!=='enable')assert.equal(button.disabled,true);}});
const reduced=await initialized({reduced:true});reduced.visible(reduced.viewport('1'));reduced.flushTextures();
check('reduced-motion leaves day map static until explicit enable',()=>{assert.equal(reduced.state('1').mode,'static');assert.equal(reduced.window.__dayMaps.liveContexts,0);});
reduced.figures[0].querySelector('[data-map-action="enable"]').click();reduced.flushTextures();reduced.frame();
check('reduced-motion explicit enable performs only requested draw',()=>{assert.equal(reduced.state('1').mode,'webgl');const n=reduced.state('1').frames;reduced.frame();assert.equal(reduced.state('1').frames,n);});
const overview=harness();const maps=await overview.load('assets/map.js');let handle=maps.createMap(places);overview.visible(overview.stage);overview.frame();overview.toggle.click();
check('overview pause button matches actual pause state',()=>{assert.equal(handle.paused,true);assert.equal(overview.toggle.textContent,'繼續自轉');assert.equal(overview.toggle.getAttribute('aria-pressed'),'true');});
handle.dispose();handle=maps.createMap(places);overview.visible(overview.stage);overview.frame();
check('overview dispose/recreate resets text and aria-pressed to actual state',()=>{assert.equal(handle.paused,false);assert.equal(overview.toggle.textContent,'暫停自轉');assert.equal(overview.toggle.getAttribute('aria-pressed'),'false');assert.equal(handle.running,true);});
const slow=harness({slowFetch:true});await slow.load('assets/main.js');slow.photo.click();
check('photo lightbox works while map fetch never resolves',()=>{assert.equal(slow.lightbox.open,true);assert.equal(slow.lightbox.querySelector('.lightbox-image').children.length,1);});
slow.lightbox.close();slow.figures[0].querySelector('.day-map-open').click();
check('static-map lightbox works while map fetch never resolves',()=>{assert.equal(slow.lightbox.open,true);assert.equal(slow.lightbox.classList.contains('is-map'),true);assert.equal(slow.lightbox.querySelector('.lightbox-image').querySelector('img').loading,'eager');});
const html=await fs.readFile(new URL('itinerary/index.html',root),'utf8');
check('real HTML action buttons start disabled before JavaScript',()=>{const tags=[...html.matchAll(/<button\b[^>]*data-map-action="(zoom-in|zoom-out|reset|rotate-left|rotate-right)"[^>]*>/g)];assert.ok(tags.length>=9);for(const [tag]of tags)assert.match(tag,/\bdisabled\b/);});
const memoir=harness({memoir:true});await memoir.load('assets/main.js');
// Resolve the actual async loader/import chain without timers or a browser.
for(let turn=0;turn<100&&!memoir.window.__mapDebug;turn++)await new Promise(resolve=>setImmediate(resolve));
const expectedHome=JSON.parse(await fs.readFile(new URL('evidence/round8-home-places.json',root),'utf8'));
check('memoir loader preserves all three pre-change place lists',()=>{
  const actual=memoir.document.querySelector('#map-place-list').children.map(p=>p.textContent);
  assert.deepEqual(actual,Object.values(expectedHome.lists));
});
check('memoir renderer receives only original locations and creates identical location labels',()=>{
  assert.equal(memoir.window.__mapDebug.points,expectedHome.places.length);
  assert.deepEqual(memoir.labels.children.filter(p=>p.className==='map-pin-label').map(p=>p.textContent),['浦東機場','龍陽路','南京東路','豫園','七寶老街','田子坊','雙遼支路','嘉陵路','四行倉庫']);
});
console.log(`PASS ${checks} behavioral checks; actual modules + vendored Three; mocked DOM, GPU, observers, RAF, texture/network boundaries.`);
console.log('MOCK DETAIL: overview non-bubbling context-lost event is dispatched separately to stage capture and canvas target handlers; native capture propagation is not simulated.');
console.log('NOT COVERED: real Safari/iPad context recycling, actual pixels/WebGL driver, native layout/touch/focus. Browser acceptance remains separate.');
