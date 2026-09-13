import * as THREE from 'three';
import type { GameState } from '../types';

/** Face-down captured-card piles, with stable irregular placement and count-based height. */
export class WonCardStacks extends THREE.Group {
  private piles:THREE.InstancedMesh[]=[];
  private signature='';

  /** Allocate a reusable pile for each relative seat using the existing card resources.
   * @param card Prototype with shared card geometry and reverse-side materials.
   */
  constructor(card:THREE.Mesh){
    super();
    this.name='Captured card stacks';
    for(let seat=0;seat<4;seat++){
      const pile=new THREE.InstancedMesh(card.geometry,card.material,56);
      pile.name=`Captured cards at relative seat ${seat}`;
      pile.count=0;pile.visible=false;pile.castShadow=true;pile.receiveShadow=true;
      pile.frustumCulled=false;
      this.piles.push(pile);this.add(pile);
    }
  }

  /** Synchronize pile sizes from authoritative player counts, retaining existing offsets.
   * @param state Latest game snapshot, including seat and round identifiers.
   */
  update(state:GameState):void{
    const counts=state.players.map(player=>player.card_stack_count);
    const signature=JSON.stringify([state.game_id,state.current_round,state.player_idx,counts]);
    if(signature===this.signature)return;
    this.signature=signature;
    const transform=new THREE.Object3D();
    for(let seat=0;seat<4;seat++){
      const absoluteSeat=(state.player_idx+seat)%4;
      const count=Math.max(0,Math.min(56,counts[absoluteSeat]));
      const pile=this.piles[seat];
      pile.count=count;pile.visible=count>0;
      const angle=seat*Math.PI/2;
      const distance=seat%2===0?1.45:2.25;
      const tangent=seat%2===0?1.35:.65;
      pile.position.set(Math.sin(angle)*distance+Math.cos(angle)*tangent,1.66,
                        Math.cos(angle)*distance-Math.sin(angle)*tangent);
      pile.rotation.y=angle;
      for(let index=0;index<count;index++){
        const seed=state.current_round*4099+absoluteSeat*113+index*17;
        const x=this.scatter(seed)*.16;
        const z=this.scatter(seed+5)*.16;
        const yaw=this.scatter(seed+9)*.3;
        transform.position.set(x,.012+index*.022,z);
        transform.rotation.set(-Math.PI/2,0,yaw);
        transform.scale.set(1,1,1.5);
        transform.updateMatrix();pile.setMatrixAt(index,transform.matrix);
      }
      pile.instanceMatrix.needsUpdate=true;
    }
  }

  /** Return a deterministic signed offset for one card component.
   * @param seed Stable card/component identifier.
   * @returns Pseudo-random number between minus one and one.
   */
  private scatter(seed:number):number{
    const value=Math.sin(seed*12.9898)*43758.5453;
    return (value-Math.floor(value))*2-1;
  }

  /** Hide captured piles when leaving a table without releasing shared card assets. */
  reset():void{
    this.signature='';
    for(const pile of this.piles){pile.count=0;pile.visible=false;}
  }

  /** Release instancing buffers while leaving shared geometry and textures to their owner. */
  dispose():void{for(const pile of this.piles)pile.dispose();}
}
