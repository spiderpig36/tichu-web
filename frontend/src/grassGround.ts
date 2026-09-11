import * as THREE from 'three';

/** Create a seamless grass texture from overlapping blades and mottled soil.
 * @returns Repeatable color texture shared by the garden ground material.
 * @throws Error If a canvas drawing context is unavailable.
 */
export function grassTexture():THREE.CanvasTexture{
  const canvas=document.createElement('canvas');canvas.width=canvas.height=1024;
  const context=canvas.getContext('2d');
  if(!context)throw new Error('Grass texture drawing context unavailable');
  context.fillStyle='#354722';context.fillRect(0,0,1024,1024);
  let state=73;
  /** Return a deterministic pseudo-random value between zero and one. */
  function random():number{state=(Math.imul(state,1664525)+1013904223)>>>0;return state/4294967296;}
  for(let i=0;i<65000;i++){
    const x=random()*1024,y=random()*1024;
    const angle=random()*Math.PI*2,length=3+random()*13;
    const shade=random();
    context.strokeStyle=`rgb(${35+shade*38},${51+shade*48},${22+shade*20})`;
    context.lineWidth=.7+random()*1.3;
    const dx=Math.cos(angle)*length,dy=Math.sin(angle)*length;
    for(const ox of [-1024,0,1024])for(const oy of [-1024,0,1024]){
      if(x+ox < -16||x+ox>1040||y+oy < -16||y+oy>1040)continue;
      context.beginPath();context.moveTo(x+ox,y+oy);context.lineTo(x+ox+dx,y+oy+dy);context.stroke();
    }
  }
  const texture=new THREE.CanvasTexture(canvas);
  texture.colorSpace=THREE.SRGBColorSpace;
  texture.wrapS=texture.wrapT=THREE.RepeatWrapping;
  texture.anisotropy=8;
  return texture;
}

/** Apply grass in world-space meters so cube UV packing cannot stretch the blades.
 * @param garden Loaded garden hierarchy containing the moss ground.
 * @param texture Shared grass color texture.
 */
export function applyGrass(garden:THREE.Group,texture:THREE.Texture):void{
  garden.updateMatrixWorld(true);
  garden.traverse(obj=>{
    if(!(obj instanceof THREE.Mesh)||!(obj.material instanceof THREE.MeshStandardMaterial)||obj.material.name!=='Garden moss')return;
    const positions=obj.geometry.getAttribute('position');
    const uv=new Float32Array(positions.count*2);
    const point=new THREE.Vector3();
    for(let i=0;i<positions.count;i++){
      point.fromBufferAttribute(positions,i).applyMatrix4(obj.matrixWorld);
      uv[i*2]=point.x/2.5;uv[i*2+1]=point.z/2.5;
    }
    obj.geometry.setAttribute('uv',new THREE.BufferAttribute(uv,2));
    obj.material.map=texture;obj.material.color.set(0xffffff);
    obj.material.roughness=1;obj.material.needsUpdate=true;
  });
}
