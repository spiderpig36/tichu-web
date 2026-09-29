import { TichuAnnouncements } from '../tichuAnnouncements';
import { birdStops, birdStop, birdPose, birdDuration } from './birdForaging';
import { WonCardStacks } from './wonCardStacks';
import * as THREE from 'three';
import { Backgrounds } from '../backgrounds';
import { cardSounds } from '../cardSounds';
import { specialCards } from '../specialCards';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CardDTO, GameState, GameEvent } from '../types';

/** Resolve a card's locally served scanned image.
 * @param card Visible card identity.
 * @returns Card image URL.
 */
export function cardImage(card: CardDTO): string {
  const special: Record<number, string> = {0:'dog',1:'mahjong',50:'phoenix',100:'dragon'};
  const suits: Record<string,string> = {JADE:'jade',SWORDS:'sword',PAGODE:'pagoda',STAR:'star'};
  return `/cards/${special[card.value] ?? `${suits[card.color]}-${card.value}`}.png`;
}

/** Persistent WebGL garden, pickable 3D hands and synchronized table animations. */
export class TableRenderer {
  private scene = new THREE.Scene();
  private announcements=new TichuAnnouncements();
  private backgrounds:Backgrounds;
  private camera = new THREE.PerspectiveCamera(48, 1, .05, 1000);
  private renderer: THREE.WebGLRenderer;
  private effectRenderer: THREE.WebGLRenderer;
  private effectScene = new THREE.Scene();
  private controls: OrbitControls;
  private hand = new THREE.Group();
  private table = new THREE.Group();
  private opponents = new THREE.Group();
  private wonCards:WonCardStacks;
  private effects = new THREE.Group();
  private raycaster = new THREE.Raycaster();
  private textures = new Map<string, THREE.Texture>();
  private materialCache = new Map<string, THREE.MeshStandardMaterial>();
  private geometry = new THREE.BoxGeometry(.56,.88,.004);
  private edge = new THREE.MeshStandardMaterial({color:0xe6dec5,roughness:.7});
  private resizeObserver: ResizeObserver;
  private select: (index:number)=>void;
  private swipe: ()=>void;
  private handKey = '';
  private tableKey = '';
  private eventCursor = -1;
  private lastFrame = performance.now();
  private down: {x:number;y:number;index:number|null}|null = null;
  private look = false;
  private active = false;
  private dead = false;
  private prototypes = new Map<string,{scene:THREE.Group;animations:THREE.AnimationClip[]}>();
  private state: GameState|null = null;
  private selected = new Set<number>();

  /** Mount the WebGL scene and load the authored Blender garden.
   * @param container Canvas host.
   * @param select Card selection callback.
   * @param swipe Play gesture callback.
   * @param report Asset load status callback.
   * @param settingsHost Persistent settings panel receiving background controls.
   * @throws Error If WebGL cannot be initialized.
   */
  constructor(private container: HTMLElement, select:(index:number)=>void, swipe:()=>void, report:(message:string)=>void, settingsHost:HTMLElement) {
    this.select=select; this.swipe=swipe;
    this.renderer=new THREE.WebGLRenderer({antialias:true,powerPreference:'high-performance'});
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    this.renderer.outputColorSpace=THREE.SRGBColorSpace;
    this.renderer.toneMapping=THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure=1.25;
    this.renderer.shadowMap.enabled=true;
    this.renderer.shadowMap.type=THREE.PCFSoftShadowMap;
    container.append(this.renderer.domElement);
    this.effectRenderer=new THREE.WebGLRenderer({antialias:true,alpha:true,powerPreference:'high-performance'});
    this.effectRenderer.setPixelRatio(Math.min(devicePixelRatio,1.75));
    this.effectRenderer.outputColorSpace=this.renderer.outputColorSpace;
    this.effectRenderer.toneMapping=this.renderer.toneMapping;
    this.effectRenderer.toneMappingExposure=this.renderer.toneMappingExposure;
    this.effectRenderer.setClearColor(0,0);
    this.effectRenderer.domElement.className='creature-overlay';
    document.body.append(this.effectRenderer.domElement);
    this.effectScene.add(new THREE.HemisphereLight(0xc3e5ee,0x345635,2.3));
    const creatureLight=new THREE.DirectionalLight(0xffd6a0,3.4);
    creatureLight.position.set(-7,14,6);
    this.effectScene.add(creatureLight,this.effects);
    this.scene.background=new THREE.Color('#172c34');
    this.scene.fog=new THREE.FogExp2('#172c34',.019);
    this.scene.add(new THREE.HemisphereLight(0xc3e5ee,0x345635,2.3));
    const sun=new THREE.DirectionalLight(0xffd6a0,3.4);
    sun.position.set(-7,14,6); sun.castShadow=true;
    sun.shadow.mapSize.set(2048,2048);
    Object.assign(sun.shadow.camera,{left:-14,right:14,top:14,bottom:-14,near:1,far:45});
    sun.shadow.bias=-.001; this.scene.add(sun);
    for(const [x,z] of [[-4,-4],[4,-4],[-4,4],[4,4]]) {
      const lamp=new THREE.PointLight(0xffa34e,12,5,2); lamp.position.set(x,1.4,z);this.scene.add(lamp);
    }
    this.wonCards=new WonCardStacks(this.card());
    this.scene.add(this.camera,this.table,this.opponents,this.wonCards);
    this.camera.add(this.hand);
    this.controls=new OrbitControls(this.camera,this.renderer.domElement);
    this.controls.enableDamping=true;this.controls.enablePan=false;this.controls.minDistance=4;this.controls.maxDistance=22;
    this.controls.maxPolarAngle=Math.PI*.48;
    this.resetCamera(false);
    this.backgrounds=new Backgrounds(this.scene,settingsHost,sun);
    for(const kind of ['dragon','phoenix','dog','bird']) new GLTFLoader().load(`/models/${kind}.glb?v=5`,g=>this.prototypes.set(kind,{scene:g.scene,animations:g.animations}),undefined,()=>{});
    this.renderer.domElement.addEventListener('pointerdown',this.pointerDown);
    this.renderer.domElement.addEventListener('pointerup',this.pointerUp);
    this.resizeObserver=new ResizeObserver(()=>this.resize());
    this.resizeObserver.observe(container);
    this.renderer.setAnimationLoop(this.animate);
    this.resize();
  }

  /** Clear the departed game's objects and restore the garden camera. */
  resetSession():void {
    cardSounds.stop();this.announcements.clear();
    this.hand.clear();this.table.clear();this.opponents.clear();this.wonCards.reset();
    for(const effect of [...this.effects.children])this.removeEffect(effect);this.handKey='';this.tableKey='';this.eventCursor=-1;
    this.state=null;this.selected.clear();this.active=false;this.down=null;
    this.resetCamera(false);
  }

  /** Switch between scenic lobby and the player's table view.
   * @param active Whether a game is active.
   */
  setActive(active:boolean):void {if(this.active!==active){this.active=active;this.resetCamera(active);}}

  /** Report whether the active camera is in look-around mode.
   * @returns Whether player-relative labels should be hidden.
   */
  get lookingAround():boolean {return this.look;}

  /** Toggle drag-to-look controls.
   * @returns Whether free look is enabled.
   */
  toggleLook():boolean {this.look=!this.look;document.body.classList.toggle('look-around',this.look);this.controls.enabled=this.look;this.hand.visible=!this.look;return this.look;}

  /** Restore a comfortable view of the table or garden.
   * @param playing Whether to use the seated camera.
   */
  resetCamera(playing=this.active):void {
    this.look=false;document.body.classList.remove('look-around');this.controls.enabled=!playing;this.hand.visible=playing;
    this.camera.position.set(...(playing?[0,4.5,6.6]:[11,9,14]) as [number,number,number]);
    this.controls.target.set(0,playing?1.5:1,-(playing?0:2));this.controls.update();
  }

  /** Cache a face material for a card image.
   * @param url Image URL.
   * @returns Reusable face material.
   */
  private face(url:string):THREE.MeshStandardMaterial {
    let mat=this.materialCache.get(url);
    if(!mat){const texture=new THREE.TextureLoader().load(url);texture.colorSpace=THREE.SRGBColorSpace;texture.anisotropy=4;this.textures.set(url,texture);mat=new THREE.MeshStandardMaterial({map:texture,roughness:.8});this.materialCache.set(url,mat);}
    return mat;
  }

  /** Create a solid card with scanned front and patterned reverse.
   * @param card Optional visible face; omitted for a hidden hand.
   * @returns Card mesh.
   */
  private card(card?:CardDTO):THREE.Mesh {
    const front=this.face(card?cardImage(card):'/cards/back.png');
    const mesh=new THREE.Mesh(this.geometry,[this.edge,this.edge,this.edge,this.edge,front,this.face('/cards/back.png')]);
    mesh.castShadow=true;mesh.receiveShadow=true;return mesh;
  }

  /** Apply a snapshot without recreating the renderer or unchanged meshes.
   * @param state Authenticated snapshot.
   * @param selected Current hand indices.
   */
  update(state:GameState,selected:Set<number>):void {
    this.state=state;this.selected=new Set(selected);
    const cards=state.players[state.player_idx].hand??[];
    const key=JSON.stringify(cards);
    if(key!==this.handKey){this.handKey=key;this.hand.clear();cards.forEach((card,index)=>{const mesh=this.card(card);mesh.userData.index=index;this.hand.add(mesh);});}
    this.layoutHand();this.wonCards.update(state);
    const tableKey=JSON.stringify(state.current_play_cards);
    if(tableKey!==this.tableKey){
      this.tableKey=tableKey;this.table.clear();
      const from=(state.current_play_player_idx??state.player_idx)-state.player_idx;
      state.current_play_cards.forEach((card,index)=>{
        const mesh=this.card(card);mesh.rotation.x=-Math.PI/2;
        const target=new THREE.Vector3((index-(state.current_play_cards.length-1)/2)*.42,1.68+index*.004,0);
        const angle=from*Math.PI/2;mesh.position.set(Math.sin(angle)*3,2.2,Math.cos(angle)*3);
        mesh.userData.target=target;this.table.add(mesh);
      });
    }
    this.opponents.clear();
    for(let offset=1;offset<4;offset++){
      const count=state.players[(state.player_idx+offset)%4].hand_count;
      const angle=offset*Math.PI/2;
      const fan=new THREE.Group();
      const distance=offset===2?2.85:3.55;
      fan.position.set(Math.sin(angle)*distance,2.35,Math.cos(angle)*distance);
      fan.rotation.set(-.15,angle,0,'YXZ');
      for(let i=0;i<count;i++){
        const mesh=this.card();
        const spread=i-(count-1)/2;
        mesh.scale.setScalar(.85);
        mesh.position.set(spread*.16,-Math.abs(spread)*.012,i*.002);
        mesh.rotation.z=-spread*.055;
        fan.add(mesh);
      }
      this.opponents.add(fan);
    }

    if(this.eventCursor<0){this.eventCursor=state.revision;return;}
    for(const event of state.events) if(event.id>this.eventCursor)this.effect(event);
    this.eventCursor=state.revision;
  }

  /** Fan the player's 3D hand into the lower camera view. */
  private layoutHand():void {
    const count=this.hand.children.length;
    const width=2*Math.tan(THREE.MathUtils.degToRad(this.camera.fov/2))*2.1*this.camera.aspect;
    const scale=Math.min(.7,width/(Math.max(count-1,1)*.31+.7));
    this.hand.children.forEach((mesh,index)=>{
      const offset=index-(count-1)/2;const selected=this.selected.has(index);
      mesh.scale.setScalar(scale);
      mesh.position.set(offset*.30*scale,-.69+Math.abs(offset)*-.006+(selected?.14:0),-2.1+index*.001);
      mesh.rotation.z=-offset*.023;
      (mesh as THREE.Mesh).material = [this.edge,this.edge,this.edge,this.edge,this.face(cardImage(this.state!.players[this.state!.player_idx].hand![index])),this.face('/cards/back.png')];
    });
  }

  /** Pick a card using its actual projected mesh.
   * @param event Pointer coordinates.
   * @returns Selected card index or null.
   */
  private hit(event:PointerEvent):number|null {
    const r=this.renderer.domElement.getBoundingClientRect();
    this.raycaster.setFromCamera(new THREE.Vector2((event.clientX-r.left)/r.width*2-1,-(event.clientY-r.top)/r.height*2+1),this.camera);
    return this.raycaster.intersectObjects(this.hand.children)[0]?.object.userData.index??null;
  }

  /** Begin a card gesture.
   * @param event Pointer event.
   */
  private pointerDown=(event:PointerEvent):void=>{if(this.look||!this.active)return;this.down={x:event.clientX,y:event.clientY,index:this.hit(event)};};

  /** Select on tap or play an upward swipe.
   * @param event Pointer event.
   */
  private pointerUp=(event:PointerEvent):void=>{
    if(!this.down)return;const down=this.down;this.down=null;
    if(down.y-event.clientY>55&&Math.abs(down.x-event.clientX)<150){if(down.index!==null&&!this.selected.has(down.index))this.select(down.index);this.swipe();}
    else if(Math.hypot(down.x-event.clientX,down.y-event.clientY)<12&&down.index!==null)this.select(down.index);
  };

  /** Spawn a special creature or bomb burst above the table.
   * @param event Newly received public event.
   */
  private effect(event:GameEvent):void {
    if((event.kind==='tichu'||event.kind==='grand_tichu')&&event.player_idx!==null){
      const seat=(event.player_idx-(this.state?.player_idx??0)+4)%4;
      this.announcements.announce(['You','Right opponent','Your partner','Left opponent'][seat],event.kind==='grand_tichu');
    }
    for(const kind of specialCards(event)){cardSounds.play(kind);this.spawnCreature(kind,event.player_idx);}
    if(event.kind==='bomb')this.spawnCreature('bomb',event.player_idx);
  }

  /** Show an individual creature or bomb, including plays containing multiple specials.
   * @param kind Creature identity or bomb effect.
   * @param player Acting seat, used for the dog’s delivery route.
   */
  private spawnCreature(kind:string,player:number|null):void {
    const group=new THREE.Group();group.userData={born:performance.now(),kind:kind,seat:((player??0)-(this.state?.player_idx??0)+4)%4};group.position.y=2.0;
    const model=this.prototypes.get(kind);
    if(model){
      const clone=model.scene.clone(true);clone.scale.setScalar(.65);group.add(clone);
      const mixer=new THREE.AnimationMixer(clone);
      for(const clip of model.animations)mixer.clipAction(clip).play();
      group.userData.mixer=mixer;group.userData.model=clone;
      const materials=new Map<THREE.Material,THREE.Material>();
      clone.traverse(part=>{
        if(part instanceof THREE.Mesh){
          const originals:THREE.Material[]=Array.isArray(part.material)?part.material:[part.material];
          const copies=originals.map(original=>{
            let copy=materials.get(original);
            if(!copy){copy=original.clone();copy.transparent=true;materials.set(original,copy);}
            return copy;
          });
          part.material=Array.isArray(part.material)?copies:copies[0];
        }
        if(part.name==='Bird_pecking_head'||part.name==='Bird pecking head'){
          group.userData.head=part;group.userData.headY=part.position.y;
        }
        if(part.name.startsWith('bird_foot_')){(group.userData.feet??=[]).push(part);}
        if(part.name==='Carried_stick'||part.name==='Carried stick')group.userData.stick=part;
      });
      group.userData.materials=[...materials.values()];
    }
    if(kind==='bird'){
      const corn=new THREE.Group();
      for(let i=0;i<birdStops.length;i++){
        const stop=birdStop(i);
        const kernel=new THREE.Mesh(new THREE.SphereGeometry(.028,8,6),new THREE.MeshStandardMaterial({color:i%2?0xe9b33f:0xf6d779,roughness:.85}));
        kernel.scale.set(1,.55,.7);kernel.position.set(stop.cornX,1.665,stop.cornZ);
        corn.add(kernel);
      }
      this.effects.add(corn);group.userData.corn=corn;
    }
    const colors:Record<string,number>={dragon:0xffb94f,phoenix:0xff6534,dog:0x94dcca,bird:0xeee7a6,bomb:0xff8838};
    const positions=new Float32Array((kind==='bird'||kind==='dog'?0:180)*3);
    for(let i=0;i<positions.length;i++)positions[i]=(Math.random()-.5)*2;
    const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.BufferAttribute(positions,3));
    const particles=new THREE.Points(geo,new THREE.PointsMaterial({color:colors[kind],size:.06,transparent:true,blending:THREE.AdditiveBlending,depthWrite:false}));
    group.add(particles);this.effects.add(group);
  }

  /** Release a finished effect without disposing shared creature meshes.
   * @param effect Transient creature or particle group.
   */
  private removeEffect(effect:THREE.Object3D):void {
    const corn=effect.userData.corn as THREE.Group|undefined;
    if(corn){corn.traverse(obj=>{if(obj instanceof THREE.Mesh){obj.geometry.dispose();(obj.material as THREE.Material).dispose();}});this.effects.remove(corn);}
    const mixer=effect.userData.mixer as THREE.AnimationMixer|undefined;
    if(mixer){mixer.stopAllAction();mixer.uncacheRoot(effect.userData.model);}
    effect.traverse(obj=>{if(obj instanceof THREE.Points){obj.geometry.dispose();(obj.material as THREE.Material).dispose();}});
    for(const material of (effect.userData.materials??[]) as THREE.Material[])material.dispose();
    this.effects.remove(effect);
  }

  /** Advance authored joint animations, creature paths and camera damping. */
  private animate=():void=>{
    const now=performance.now(),delta=Math.min((now-this.lastFrame)/1000,.1);this.lastFrame=now;
    this.controls.update();this.backgrounds.update(now/1000);
    for(const mesh of this.table.children){if(mesh.userData.target)mesh.position.lerp(mesh.userData.target,1-Math.exp(-8*delta));}
    for(const effect of [...this.effects.children]){
      if(effect.userData.born===undefined)continue;
      const age=(now-effect.userData.born)/1000,kind=effect.userData.kind;
      const duration=kind==='bomb'?3:kind==='dog'?7:kind==='bird'?birdDuration:7;
      if(age>duration){this.removeEffect(effect);continue;}
      const mixer=effect.userData.mixer as THREE.AnimationMixer|undefined;
      mixer?.update(delta);
      const fade=THREE.MathUtils.clamp((duration-age)/.18,0,1);
      const envelope=kind==='bomb'?Math.min(1,age/.3,(duration-age)/.6):Math.min(1,age/.3);
      effect.scale.setScalar(Math.max(.001,envelope));
      for(const material of (effect.userData.materials??[]) as THREE.Material[]){material.opacity=fade;material.depthWrite=fade===1;}
      if(kind==='dragon'){
        effect.position.set(Math.sin(age*.7)*.2,2.05+Math.sin(age*1.2)*.1,0);
        effect.rotation.y=Math.sin(age*.5)*.22;
      }else if(kind==='dog'){
        const angle=effect.userData.seat*Math.PI/2;
        const start=new THREE.Vector3(Math.sin(angle)*2.25,1.63,Math.cos(angle)*1.5);
        const progress=THREE.MathUtils.clamp((age-.5)/4.5,0,1);
        effect.position.set(start.x*(1-2*progress),1.63+Math.sin(progress*Math.PI)*Math.abs(Math.sin(age*9))*.025,start.z*(1-2*progress));
        effect.rotation.y=Math.atan2(start.z,-start.x);
        if(progress===1){
          if(mixer)mixer.timeScale=0;
          const stick=effect.userData.stick as THREE.Object3D|undefined;
          if(stick&&!effect.userData.delivered){
            effect.updateMatrixWorld(true);effect.attach(stick);
            effect.userData.delivered=true;effect.userData.stickY=stick.position.y;
          }
          if(stick){const drop=THREE.MathUtils.clamp((age-5)/.55,0,1);stick.position.y=THREE.MathUtils.lerp(effect.userData.stickY,.055,drop);}
        }
      }else if(kind==='bird'){
        const pose=birdPose(age);
        effect.position.set(pose.x,1.55+Math.abs(pose.gait)*.15,pose.z);
        effect.rotation.set(0,pose.heading,pose.gait*.25);
        const peck=pose.peck;
        for(const foot of (effect.userData.feet??[]) as THREE.Object3D[]){
          const step=pose.gait*(foot.name.endsWith('_-1')?1:-1);
          foot.position.z=step;foot.position.y=.4+Math.max(0,step)*.6;
        }
        const head=effect.userData.head as THREE.Object3D|undefined;
        if(head){head.rotation.x=peck*1.05;head.position.y=effect.userData.headY-peck*.3;}
        const corn=effect.userData.corn as THREE.Group|undefined;
        corn?.children.forEach((kernel,index)=>{kernel.visible=index>=pose.eaten;});
      }else if(kind==='phoenix'){
        effect.position.set(Math.sin(age*1.8)*.6,2.15+Math.sin(Math.min(age/7,1)*Math.PI)*1.5,Math.cos(age)*.4);
        effect.rotation.y=Math.sin(age*.8)*.65;
      }
      for(const obj of effect.children)if(obj instanceof THREE.Points){obj.scale.setScalar(kind==='bomb'?age*3:1+age*.5);(obj.material as THREE.PointsMaterial).opacity=Math.max(0,1-age/duration)*.65*(kind==='bomb'?1:fade);}
    }
    this.renderer.render(this.scene,this.camera);
    this.effectRenderer.render(this.effectScene,this.camera);
  };

  /** Resize projection and retain a readable hand on narrow screens. */
  private resize():void {const w=this.container.clientWidth,h=this.container.clientHeight;this.camera.aspect=w/Math.max(h,1);this.camera.updateProjectionMatrix();this.renderer.setSize(w,h);this.effectRenderer.setSize(w,h);if(this.state)this.layoutHand();}

  /** Release WebGL resources and all registered listeners. */
  dispose():void {
    document.body.classList.remove('look-around');
    this.announcements.dispose();
    this.wonCards.dispose();this.backgrounds.dispose();cardSounds.stop();this.dead=true;this.renderer.setAnimationLoop(null);for(const effect of [...this.effects.children])this.removeEffect(effect);this.resizeObserver.disconnect();this.controls.dispose();
    this.renderer.domElement.removeEventListener('pointerdown',this.pointerDown);this.renderer.domElement.removeEventListener('pointerup',this.pointerUp);
    this.scene.traverse((obj)=>{if(obj instanceof THREE.Mesh)obj.geometry.dispose();});
    this.textures.forEach(t=>t.dispose());this.materialCache.forEach(m=>m.dispose());this.edge.dispose();this.renderer.dispose();this.renderer.domElement.remove();this.effectRenderer.dispose();this.effectRenderer.domElement.remove();
  }
}
