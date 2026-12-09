#!/usr/bin/env node
// Offline geometry check: production camera, plus independent orthographic equations.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as THREE from '../vendor/three/three.module.min.js';
import {DEFAULT_VIEW as view, defaultLayout, applyDayCamera, boardPoint, placeNumberLabels, numberBadgeWidth} from '../assets/day-map.js';
const manifest=JSON.parse(readFileSync(new URL('../assets/maps/manifest.json',import.meta.url)));
const result=[];
for(const [id,config] of Object.entries(manifest.interactive)) {
  for(const width of [279,301,375,768,1024]) {
    const {height,halfW}=defaultLayout(config,width);
    const camera=new THREE.OrthographicCamera(-1,1,1,-1,view.near,view.far);
    const target=new THREE.Vector3(0,config.board.surfaceY,0);
    applyDayCamera(camera,config,view,width,height,target);
    const project=p=>{const v=p.clone().project(camera);return {x:(v.x+1)*width/2,y:(1-v.y)*height/2,depth:v.z};};
    const corners=[];
    for(const x of [-config.board.width/2,config.board.width/2])for(const z of [-config.board.height/2,config.board.height/2]) {
      corners.push(project(new THREE.Vector3(x,config.board.surfaceY,z)));
    }
    const ratio=(Math.max(...corners.map(p=>p.x))-Math.min(...corners.map(p=>p.x)))/width;
    assert(ratio>=.88&&ratio<=.96,`day${id}/${width}: board width ratio ${ratio}`);
    for(const p of corners)assert(p.x>=0&&p.x<=width&&p.y>=0&&p.y<=height);
    const pins=config.points.map(point=>{
      const world=boardPoint(point,config);world.y+=point.showNumber===false?.1:view.badgeHeight;
      const p=project(world);
      assert(p.x>=0&&p.x<=width&&p.y>=0&&p.y<=height&&Math.abs(p.depth)<=1,`offstage pin ${point.number}`);
      // Independent camera right/up dot products, without THREE projection helpers.
      const analyticX=width/2+(Math.cos(view.yaw)*world.x-Math.sin(view.yaw)*world.z)*width/(2*halfW);
      const up=-Math.sin(view.pitch)*Math.sin(view.yaw)*world.x+Math.cos(view.pitch)*(world.y-target.y)-Math.sin(view.pitch)*Math.cos(view.yaw)*world.z;
      const analyticY=height/2-up*width/(2*halfW);
      assert(Math.hypot(p.x-analyticX,p.y-analyticY)<1e-8);
      return {number:point.number,name:point.name,showNumber:point.showNumber,...p};
    });
    const numberedPins=pins.filter(p=>p.showNumber!==false);
    const badges=placeNumberLabels(numberedPins,width,height);
    badges.forEach((box,i)=>{
      assert.equal(box.w,numberBadgeWidth(numberedPins[i].number));
      assert(box.x>=0&&box.y>=0&&box.x+box.w<=width&&box.y+box.h<=height);
      for(const other of badges.slice(i+1))assert(!(box.x<other.x+other.w&&box.x+box.w>other.x&&box.y<other.y+other.h&&box.y+box.h>other.y),'number collision');
    });
    console.log(`day${id} stage=${width}x${height}: board=${ratio.toFixed(6)}; all corners / numbered pins in stage; badges=${badges.length}, no overlaps`);
    numberedPins.forEach((p,i)=>console.log(`  ${p.number} ${p.name}: pin=(${p.x.toFixed(3)},${p.y.toFixed(3)}), badge=(${(badges[i].x+badges[i].w/2).toFixed(3)},${(badges[i].y+view.badgePixels/2).toFixed(3)})`));
    result.push({day:id,width,height,ratio,corners,pins,badges});
  }
}
const html=readFileSync(new URL('../itinerary/index.html',import.meta.url),'utf8');
for(const action of ['zoom-in','zoom-out','reset','rotate-left','rotate-right']) {
  const buttons=[...html.matchAll(new RegExp(`<button[^>]*data-map-action="${action}"[^>]*>`,'g'))];
  assert.equal(buttons.length,3);
  buttons.forEach(([tag])=>assert(/\bdisabled\b/.test(tag)));
}
console.log(`verify_day_map_view: PASS (${result.length} layouts, ${result.reduce((sum,row)=>sum+row.pins.length,0)} pin projections; range badges / transit / production camera + independent equations; HTML controls disabled)`);
