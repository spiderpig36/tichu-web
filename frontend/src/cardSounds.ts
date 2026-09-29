import type { SpecialKind } from './specialCards';

/** Cached original creature sounds with gesture-gated playback and independent muting. */
class CardSounds {
  private context:AudioContext|null=null;
  private gain:GainNode|null=null;
  private buffers=new Map<SpecialKind,AudioBuffer>();
  private playing=new Set<AudioBufferSourceNode>();
  enabled=true;

  /** Restore the sound preference and prepare audio on the first user gesture. */
  constructor(){
    try{this.enabled=localStorage.getItem('tichu_card_sounds')!=='off';}catch{}
    document.addEventListener('pointerdown',this.unlock);
    document.addEventListener('keydown',this.unlock);
  }

  /** Unlock audio under browser autoplay rules and preload each short sound. */
  private unlock=():void=>{
    if(!this.enabled)return;
    try{
      if(!this.context){
        this.context=new AudioContext();this.gain=this.context.createGain();
        this.gain.gain.value=.45;this.gain.connect(this.context.destination);
        for(const kind of ['dragon','phoenix','dog','bird'] as const)void this.load(kind);
      }
      if(this.context.state==='suspended')void this.context.resume().catch(()=>{});
    }catch{}
  };

  /** Decode and cache a cue without delaying or interrupting game actions.
   * @param kind Creature sound to load.
   */
  private async load(kind:SpecialKind):Promise<void>{
    try{
      const response=await fetch(`/audio/${kind}.wav?v=2`);
      if(response.ok&&this.context)this.buffers.set(kind,await this.context.decodeAudioData(await response.arrayBuffer()));
    }catch{}
  }

  /** Play an already prepared cue, dropping stale or audio-blocked events.
   * @param kind Creature appearing in the current play.
   */
  play(kind:SpecialKind):void{
    const buffer=this.buffers.get(kind);
    if(!this.enabled||!buffer||!this.context||this.context.state!=='running'||!this.gain)return;
    const source=this.context.createBufferSource();source.buffer=buffer;source.connect(this.gain);
    source.onended=()=>{this.playing.delete(source);source.disconnect();};
    this.playing.add(source);source.start();
  }

  /** Stop active cues when leaving a table or muting effects. */
  stop():void{
    for(const source of this.playing){source.stop();source.disconnect();}
    this.playing.clear();
  }

  /** Toggle creature sounds without affecting garden music.
   * @returns Whether effects are enabled after the change.
   */
  toggle():boolean{
    this.enabled=!this.enabled;
    if(this.enabled)this.unlock();else this.stop();
    try{localStorage.setItem('tichu_card_sounds',this.enabled?'on':'off');}catch{}
    return this.enabled;
  }
}

export const cardSounds=new CardSounds();
