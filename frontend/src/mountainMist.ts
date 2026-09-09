import * as THREE from 'three';

/** Low translucent mist bands between the garden walls and mountain foothills. */
export class MountainMist extends THREE.Group {
  private time={value:0};

  /** Build soft drifting layers outside the garden, fading completely below the peaks. */
  constructor(){
    super();
    this.visible=false;
    for(const radius of [27,32,38]){
      const material=new THREE.ShaderMaterial({
        uniforms:{time:this.time,layer:{value:radius}},
        vertexShader:`
          varying vec3 world;
          void main(){world=(modelMatrix*vec4(position,1.0)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(world,1.0);}
        `,
        fragmentShader:`
          varying vec3 world;
          uniform float time;
          uniform float layer;
          /** Return a stable lattice value at coordinate p. */
          float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
          /** Return smoothly interpolated noise at coordinate p. */
          float noise(vec2 p){
            vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);
            return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
          }
          /** Shade low drifting mist, with zero opacity above the foothills. */
          void main(){
            float drift=noise(world.xz*.09+vec2(time*.012,layer));
            float wisps=noise(world.xz*.24+vec2(-time*.018,world.y*.12));
            float top=5.0+drift*2.1;
            float density=(1.0-smoothstep(1.2,top,world.y))*smoothstep(-1.0,.4,world.y);
            gl_FragColor=vec4(vec3(.65,.77,.81),density*(.13+.11*wisps));
            #include <tonemapping_fragment>
            #include <colorspace_fragment>
          }
        `,
        side:THREE.BackSide,transparent:true,depthWrite:false,
      });
      const band=new THREE.Mesh(new THREE.CylinderGeometry(radius,radius,9,96,1,true),material);
      band.position.y=3.5;
      this.add(band);
    }
  }

  /** Advance the gentle drift without changing the mist layer's height.
   * @param seconds Monotonic animation time in seconds.
   */
  update(seconds:number):void{this.time.value=seconds;}

  /** Release the mist geometry and shaders. */
  dispose():void{
    for(const child of this.children){
      if(child instanceof THREE.Mesh){child.geometry.dispose();child.material.dispose();}
    }
  }
}
