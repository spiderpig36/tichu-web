import * as THREE from 'three';

/** Recycled falling droplets and short ballistic splashes at the waterfall's foot. */
export class WaterfallSpray extends THREE.Points<THREE.BufferGeometry,THREE.ShaderMaterial> {
  /** Create one GPU-animated particle draw call matching the garden's waterfall. */
  constructor(){
    const count=720;
    const geometry=new THREE.BufferGeometry();
    const seeds=new Float32Array(count*4);
    for(let i=0;i<count;i++){
      seeds[i*4]=(i*.61803398875)%1;
      seeds[i*4+1]=(i*.754877666)%1;
      seeds[i*4+2]=(i*.569840296)%1;
      seeds[i*4+3]=i<count*.6?0:1;
    }
    geometry.setAttribute('position',new THREE.BufferAttribute(new Float32Array(count*3),3));
    geometry.setAttribute('seed',new THREE.BufferAttribute(seeds,4));
    const material=new THREE.ShaderMaterial({
      uniforms:{time:{value:0}},
      transparent:true,depthWrite:false,depthTest:true,
      vertexShader:`
        attribute vec4 seed;
        uniform float time;
        varying float opacity;
        /** Advance gravity-driven droplets and fading impact spray in world coordinates. */
        void main(){
          float t=fract(time*mix(.8,1.35,seed.w)+seed.x);
          vec3 p;
          if(seed.w<.5){
            p=vec3(-10.0+(seed.y-.5)*1.03,4.12-3.87*t*t,11.57-.94*t);
          }else{
            float angle=seed.y*6.2831853;
            p=vec3(-10.0+(seed.z-.5)*.85+cos(angle)*t*.24,
                   .26+(1.0+seed.z*.5)*t*(1.0-t),10.64-t*.45+sin(angle)*t*.18);
          }
          vec4 viewPosition=modelViewMatrix*vec4(p,1.0);
          gl_Position=projectionMatrix*viewPosition;
          gl_PointSize=clamp((65.0+seed.z*55.0)/max(1.0,-viewPosition.z),1.0,13.0);
          opacity=sin(t*3.14159265)*mix(.45,.3,seed.w);
        }
      `,
      fragmentShader:`
        varying float opacity;
        /** Shade soft circular water droplets without opaque sprite edges. */
        void main(){
          float radius=length(gl_PointCoord-.5)*2.0;
          if(radius>1.0)discard;
          gl_FragColor=vec4(.75,.91,.9,opacity*(1.0-smoothstep(.15,1.0,radius)));
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }
      `,
    });
    super(geometry,material);
    this.name='Waterfall droplets and impact spray';
    this.frustumCulled=false;
    this.visible=!matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  /** Advance particle lifetimes without allocating or uploading positions.
   * @param seconds Monotonic animation time in seconds.
   */
  update(seconds:number):void{this.material.uniforms.time.value=seconds;}

  /** Release particle geometry and shader resources. */
  dispose():void{this.geometry.dispose();this.material.dispose();}
}
