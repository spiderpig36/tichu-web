import { cardSounds } from './cardSounds';

/** Shared playback controls for separate original music and nature ambience tracks. */
export class GardenMusic {
  private context: AudioContext|null=null;
  private gain: GainNode|null=null;
  private sources: AudioBufferSourceNode[]=[];
  private buffers: AudioBuffer[]=[];
  private button: HTMLButtonElement;
  private volume: HTMLInputElement;
  private status: HTMLElement;
  private level=.3;

  /** Mount music controls outside the frequently refreshed game interface.
   * @param root Persistent settings container receiving audio controls.
   */
  constructor(root:HTMLElement){
    const panel=document.createElement('aside');
    panel.className='garden-music';
    panel.setAttribute('aria-label','Garden music and nature');
    panel.innerHTML='<button type="button" aria-pressed="false">♫ Music</button><label>Volume<input type="range" min="0" max="100" step="1" aria-label="Music volume"></label><button type="button" class="sound-toggle" aria-label="Card sound effects"></button><span role="status"></span>';
    root.append(panel);
    this.button=panel.querySelector('button')!;
    this.volume=panel.querySelector('input')!;
    this.status=panel.querySelector('span')!;
    const effects=panel.querySelector<HTMLButtonElement>('.sound-toggle')!;
    effects.textContent=cardSounds.enabled?'Sounds on':'Sounds off';
    effects.setAttribute('aria-pressed',String(cardSounds.enabled));
    effects.addEventListener('click',()=>{const enabled=cardSounds.toggle();effects.textContent=enabled?'Sounds on':'Sounds off';effects.setAttribute('aria-pressed',String(enabled));});
    try{const stored=localStorage.getItem('tichu_music_volume');if(stored!==null&&Number.isFinite(Number(stored)))this.level=Math.max(0,Math.min(1,Number(stored)));}catch{}
    this.volume.value=String(Math.round(this.level*100));
    this.button.addEventListener('click',()=>void this.toggle());
    this.volume.addEventListener('input',()=>this.setVolume());
  }

  /** Start or stop independent music and nature loops together after an audio gesture. */
  private async toggle():Promise<void>{
    if(this.sources.length){
      this.stop();
      this.button.textContent='♫ Music';this.button.setAttribute('aria-pressed','false');
      return;
    }
    this.button.disabled=true;
    this.status.textContent='Loading music and nature…';
    try{
      this.context??=new AudioContext();
      await this.context.resume();
      if(!this.buffers.length)this.buffers=await Promise.all(['/audio/moon-gate.mp3','/audio/garden-nature.mp3'].map(path=>this.loadTrack(path)));
      if(!this.gain){this.gain=this.context.createGain();this.gain.connect(this.context.destination);}
      this.gain.gain.setValueAtTime(this.level,this.context.currentTime);
      const start=this.context.currentTime+.03;
      for(const buffer of this.buffers){
        const source=this.context.createBufferSource();
        source.buffer=buffer;source.loop=true;
        source.connect(this.gain);this.sources.push(source);source.start(start);
      }
      this.button.textContent='♫ Mute';this.button.setAttribute('aria-pressed','true');
      this.status.textContent='';
      this.button.title='Moon Gate · Original strings with a separate water and frog ambience track';
    }catch{
      this.stop();
      this.status.textContent='Garden audio could not play. Try again.';
    }finally{this.button.disabled=false;}
  }

  /** Load and decode one independently looping audio track.
   * @param path Public audio asset URL.
   * @returns Decoded audio samples.
   * @throws Error when the audio context is unavailable or fetching or decoding fails.
   */
  private async loadTrack(path:string):Promise<AudioBuffer>{
    if(!this.context)throw new Error('Audio context unavailable');
    const response=await fetch(path);
    if(!response.ok)throw new Error('Garden audio could not load');
    return this.context.decodeAudioData(await response.arrayBuffer());
  }

  /** Stop and disconnect both tracks, retaining decoded buffers for replay. */
  private stop():void{
    for(const source of this.sources){source.stop();source.disconnect();}
    this.sources=[];
  }

  /** Apply and remember the listener's chosen volume. */
  private setVolume():void{
    this.level=Number(this.volume.value)/100;
    if(this.context&&this.gain)this.gain.gain.setTargetAtTime(this.level,this.context.currentTime,.04);
    try{localStorage.setItem('tichu_music_volume',String(this.level));}catch{}
  }
}
