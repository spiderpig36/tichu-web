import * as THREE from 'three';
import { MountainMist } from './mountainMist';
import { GardenAtmosphere } from './gardenAtmosphere';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const themes={
  garden:{label:'Open sky',model:null,sky:'#91b3c8',fog:.008,sun:3.4},
  mountain:{label:'Mountain',model:'mountain',sky:'#92b7cf',fog:.009,sun:3.4},
  cityscape:{label:'Cityscape',model:'cityscape',sky:'#879cad',fog:.008,sun:2.7},
};
type Theme=keyof typeof themes;

/** Switch distant scenery beyond the permanent garden walls. */
export class Backgrounds {
  private garden:THREE.Group|null=null;
  private gardenLoading:Promise<THREE.Group>;
  private atmosphere:GardenAtmosphere;
  private mist=new MountainMist();
  private panel:HTMLElement;
  private select:HTMLSelectElement;
  private status:HTMLElement;
  private cache=new Map<Theme,Promise<THREE.Group>>();
  private current:THREE.Group|null=null;
  private currentName:Theme='garden';
  private revision=0;
  private dead=false;
  private abort=new AbortController();

  /** Mount a persistent background selector and restore the last successful choice.
   * @param scene Scene receiving the environment.
   * @param host UI host outside the refreshed game controls.
   * @param sun Sunlight adjusted to the selected environment.
   */
  constructor(private scene:THREE.Scene,host:HTMLElement,private sun:THREE.DirectionalLight){
    this.panel=document.createElement('aside');this.panel.className='background-picker';
    this.panel.innerHTML='<label>Background <select aria-label="Background"><option value="garden">Open sky</option><option value="mountain">Mountain</option><option value="cityscape">Cityscape</option></select></label><span role="status"></span>';
    host.append(this.panel);this.select=this.panel.querySelector('select')!;this.status=this.panel.querySelector('span')!;
    this.atmosphere=new GardenAtmosphere(scene,sun);this.scene.add(this.mist);
    this.gardenLoading=this.load('garden-detailed');
    void this.gardenLoading.then(garden=>{
      if(this.dead)return;
      this.garden=garden;this.atmosphere.attachWater(garden);this.scene.add(garden);
    }).catch(()=>{if(!this.dead)this.status.textContent='Garden could not load. Reload to retry.';});
    let name:Theme='garden';
    try{const saved=localStorage.getItem('tichu_background');if(saved&&Object.hasOwn(themes,saved))name=saved as Theme;}catch{}
    this.select.value=name;
    this.select.addEventListener('change',()=>void this.switchTo(this.select.value as Theme));
    void this.switchTo(name);
  }

  /** Load a validated GLB with bounded retries, sharing requests between rapid selections.
   * @param model Model filename without its extension.
   * @returns Loaded environment hierarchy.
   * @throws Error When the asset cannot be fetched or decoded.
   */
  private async load(model:string):Promise<THREE.Group>{
    for(let attempt=0;attempt<3;attempt++){
      try{
        const response=await fetch(`/models/${model}.glb`,{cache:'no-store',signal:this.abort.signal});
        if(!response.ok)throw new Error(`HTTP ${response.status}`);
        const bytes=await response.arrayBuffer();
        if(bytes.byteLength<12||new DataView(bytes).getUint32(0,true)!==0x46546c67)throw new Error('Invalid model file');
        const gltf=await new GLTFLoader().parseAsync(bytes,'/models/');
        gltf.scene.traverse(obj=>{if(obj instanceof THREE.Mesh){obj.castShadow=true;obj.receiveShadow=true;}});
        return gltf.scene;
      }catch(error){
        if(this.dead||attempt===2)throw error;
        await new Promise(resolve=>setTimeout(resolve,750));
      }
    }
    throw new Error('Background unavailable');
  }

  /** Commit only the latest selection, retaining the current model during loading.
   * @param name Requested environment name.
   */
  private async switchTo(name:Theme):Promise<void>{
    const revision=++this.revision;
    this.status.textContent=`Loading ${themes[name].label.toLowerCase()}…`;
    let pending=this.cache.get(name);
    if(!pending){pending=themes[name].model?this.load(themes[name].model!):Promise.resolve(new THREE.Group());this.cache.set(name,pending);}
    try{
      const model=await pending;
      if(this.dead||revision!==this.revision)return;
      if(this.current)this.scene.remove(this.current);
      this.current=model;this.currentName=name;this.scene.add(model);this.mist.visible=name==='mountain';
      const theme=themes[name];
      this.scene.background=new THREE.Color(theme.sky);this.scene.fog=new THREE.FogExp2(theme.sky,theme.fog);this.sun.intensity=theme.sun;
      this.select.value=name;this.status.textContent='';
      try{localStorage.setItem('tichu_background',name);}catch{}
    }catch{
      this.cache.delete(name);
      if(this.dead||revision!==this.revision)return;
      this.select.value=this.currentName;
      this.status.textContent=`${themes[name].label} could not load. Select it to retry.`;
      if(!this.current&&name!=='garden')await this.switchTo('garden');
    }
  }

  /** Advance water animation without depending on the selected distant scenery.
   * @param seconds Animation time in seconds.
   */
  update(seconds:number):void{this.atmosphere.update(seconds);this.mist.update(seconds);}

  /** Release a cached environment's geometries and materials.
   * @param model Environment hierarchy to release.
   */
  private release(model:THREE.Group):void{
    model.traverse(obj=>{if(obj instanceof THREE.Mesh){obj.geometry.dispose();for(const material of Array.isArray(obj.material)?obj.material:[obj.material])material.dispose();}});
  }

  /** Remove the selector, cancel loading, and free cached environments. */
  dispose():void{
    this.dead=true;this.abort.abort();this.panel.remove();this.atmosphere.dispose();this.scene.remove(this.mist);this.mist.dispose();
    if(this.garden)this.scene.remove(this.garden);
    void this.gardenLoading.then(garden=>this.release(garden)).catch(()=>{});
    if(this.current)this.scene.remove(this.current);
    for(const pending of this.cache.values())void pending.then(model=>this.release(model)).catch(()=>{});
    this.cache.clear();
  }
}
