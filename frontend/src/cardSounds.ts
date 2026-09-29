import type { SpecialKind } from './specialCards';

/** Cached original creature sounds with gesture-gated playback and independent muting. */
class CardSounds {
  private context:AudioContext|null=null;
  private gain:GainNode|null=null;
  private buffers=new Map<SpecialKind,AudioBuffer>();
  private playing=new Set<AudioBufferSourceNode>();
  private callBuffers=new Map<boolean,AudioBuffer>();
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
    this.playBuffer(buffer);
  }

  /** Sound a layered gong when a Tichu call is displayed, respecting effect muting.
   * @param grand Whether to use the deeper, two-strike Grand Tichu cue.
   */
  playCall(grand:boolean):void{
    if(!this.enabled||!this.context||this.context.state!=='running'||!this.gain)return;
    let buffer=this.callBuffers.get(grand);
    if(!buffer){
      const rate=this.context.sampleRate,duration=grand?2.8:2.1;
      buffer=this.context.createBuffer(1,Math.ceil(rate*duration),rate);
      const samples=buffer.getChannelData(0),base=grand?110:146.8;
      for(let i=0;i<samples.length;i++){
        const time=i/rate;
        let sample=0;
        for(const strike of (grand?[0,.38]:[0])){
          const t=time-strike;if(t<0)continue;
          const attack=Math.min(1,t/.009);
          for(const [ratio,volume,decay] of [[1,.32,1.7],[1.52,.18,2.2],[2.14,.1,3.5],[3.8,.05,6]]){
            sample+=Math.sin(2*Math.PI*base*ratio*t)*volume*Math.exp(-decay*t)*attack;
          }
        }
        samples[i]=Math.tanh(sample)*Math.min(1,(duration-time)/.1)*.65;
      }
      this.callBuffers.set(grand,buffer);
    }
    this.playBuffer(buffer);
  }

  /** Start a decoded or synthesized cue and track it for cancellation.
   * @param buffer Audio samples to play through the effects volume control.
   */
  private playBuffer(buffer:AudioBuffer):void{
    if(!this.context||!this.gain)return;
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
