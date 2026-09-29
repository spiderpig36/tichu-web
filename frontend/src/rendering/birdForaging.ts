/** Tabletop destinations shared by the bird's route and its corn patches. */
export const birdStops = [
  {x:-.9,z:-.45},
  {x:.65,z:-.15},
  {x:-.1,z:.65},
];

const stopSeconds=1.55;
const walkSeconds=.85;
const peckSeconds=.5;
export const birdDuration=birdStops.length*stopSeconds+.2;

/** Return a stop's approach direction and corn position.
 * @param index Destination index.
 * @returns Previous position, destination, heading and feeding point.
 */
export function birdStop(index:number){
  const previous=index===0?{x:-1.4,z:-.95}:birdStops[index-1];
  const destination=birdStops[index];
  const heading=Math.atan2(destination.x-previous.x,destination.z-previous.z);
  return {previous,destination,heading,cornX:destination.x+Math.sin(heading)*.43,cornZ:destination.z+Math.cos(heading)*.43};
}

/** Sample walking, facing and pecking along the bird's tabletop route.
 * @param age Seconds since the bird appeared.
 * @returns Table position, heading, gait, peck depth and number of eaten kernels.
 */
export function birdPose(age:number){
  const index=Math.min(birdStops.length-1,Math.max(0,Math.floor(age/stopSeconds)));
  const local=Math.max(0,age-index*stopSeconds);
  const stop=birdStop(index);
  const progress=Math.min(1,local/walkSeconds);
  const smooth=progress*progress*(3-2*progress);
  const previousHeading=birdStop(Math.max(0,index-1)).heading;
  const turn=Math.atan2(Math.sin(stop.heading-previousHeading),Math.cos(stop.heading-previousHeading));
  const peck=local>=walkSeconds&&local<walkSeconds+peckSeconds?Math.pow(Math.sin((local-walkSeconds)/peckSeconds*Math.PI),4):0;
  return {
    x:stop.previous.x+(stop.destination.x-stop.previous.x)*smooth,
    z:stop.previous.z+(stop.destination.z-stop.previous.z)*smooth,
    heading:previousHeading+turn*Math.min(1,local/.4),
    gait:progress<1?Math.sin(local*22)*.06:0,
    peck,
    eaten:index+(local>=walkSeconds+peckSeconds/2?1:0),
  };
}
