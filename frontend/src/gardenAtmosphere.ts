import * as THREE from 'three';

/** Persistent visible sunlight and flowing water within the permanent garden. */
export class GardenAtmosphere {
  private sun=new THREE.Group();
  private time={value:0};

  /** Place a visible sun above the far wall and align the scene's directional light.
   * @param scene Scene receiving the sun.
   * @param light Directional sunlight to align with the visible disk.
   */
  constructor(private scene:THREE.Scene,light:THREE.DirectionalLight){
    this.sun.position.set(-28,19,-44);
    this.sun.add(new THREE.Mesh(new THREE.SphereGeometry(2.1,32,20),new THREE.MeshBasicMaterial({color:0xfff0b6,fog:false})));
    for(const [radius,opacity] of [[2.65,.1],[3.3,.045]])this.sun.add(new THREE.Mesh(new THREE.SphereGeometry(radius,24,16),new THREE.MeshBasicMaterial({color:0xffda83,transparent:true,opacity,depthWrite:false,blending:THREE.AdditiveBlending,fog:false})));
    light.position.copy(this.sun.position);light.shadow.camera.far=100;
    this.scene.add(this.sun);
  }

  /** Apply moving highlights to the authored waterfall and stream surfaces.
   * @param garden Loaded garden hierarchy.
   */
  attachWater(garden:THREE.Group):void{
    garden.traverse(obj=>{
      if(!(obj instanceof THREE.Mesh)||Array.isArray(obj.material))return;
      const name=obj.material.name;
      if(!['Waterfall flowing water','Stream flowing water'].includes(name))return;
      obj.material.dispose();
      obj.material=new THREE.ShaderMaterial({
        uniforms:{time:this.time,falling:{value:name.startsWith('Waterfall')?1:0}},
        vertexShader:'varying vec3 world; void main(){vec4 p=modelMatrix*vec4(position,1.0);world=p.xyz;gl_Position=projectionMatrix*viewMatrix*p;}',
        fragmentShader:'varying vec3 world; uniform float time; uniform float falling; void main(){float streak=pow(0.5+0.5*sin(world.x*43.0+sin(world.y*9.0)),5.0); float ripple=0.5+0.5*sin(mix(world.z*14.0+world.x*4.0,world.y*19.0,falling)+time*mix(3.0,12.0,falling)); vec3 base=mix(vec3(0.08,0.32,0.35),vec3(0.38,0.67,0.72),falling); vec3 color=mix(base,vec3(0.91,0.98,0.97),ripple*0.2+streak*falling*0.5); gl_FragColor=vec4(color,0.93);\n #include <tonemapping_fragment>\n #include <colorspace_fragment>\n}',
        side:THREE.DoubleSide,transparent:true,depthWrite:false,
      });
      obj.castShadow=false;
    });
  }

  /** Advance waterfall streaks and downstream ripples.
   * @param seconds Monotonic animation time in seconds.
   */
  update(seconds:number):void{this.time.value=seconds;}

  /** Remove and free the visible sun. */
  dispose():void{
    this.scene.remove(this.sun);
    this.sun.traverse(obj=>{if(obj instanceof THREE.Mesh){obj.geometry.dispose();obj.material.dispose();}});
  }
}
