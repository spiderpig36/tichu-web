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
        vertexShader:`
          varying vec2 flow;
          void main(){
            flow=uv;
            gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);
          }
        `,
        fragmentShader:`
          varying vec2 flow;
          uniform float time;
          uniform float falling;
          /** Return deterministic lattice noise for a two-dimensional coordinate. */
          float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
          /** Interpolate continuous noise at the supplied surface coordinate. */
          float noise(vec2 p){
            vec2 i=floor(p),f=fract(p);
            f=f*f*(3.0-2.0*f);
            return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
          }
          /** Shade irregular currents advecting at constant speed along the authored flow UVs. */
          void main(){
            vec2 p=vec2(flow.x*mix(5.0,22.0,falling),flow.y*mix(2.5,1.6,falling)-time*mix(.65,3.7,falling));
            float broad=noise(p);
            float fine=noise(p*2.13+vec2(7.2,-time*.19));
            float detail=noise(p*5.07+13.4);
            float current=broad*.55+fine*.3+detail*.15;
            float strands=smoothstep(.43,.82,current);
            float impact=mix(exp(-flow.y*2.7),smoothstep(3.7,4.8,flow.y),falling);
            float foam=smoothstep(.43,.77,fine*.65+detail*.35)*impact*.65;
            vec3 base=mix(vec3(.075,.24,.245),vec3(.15,.43,.46),falling);
            vec3 color=mix(base,vec3(.65,.83,.8),strands*mix(.22,.75,falling));
            color=mix(color,vec3(.88,.94,.91),foam);
            gl_FragColor=vec4(color,.96);
            #include <tonemapping_fragment>
            #include <colorspace_fragment>
          }
        `,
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
