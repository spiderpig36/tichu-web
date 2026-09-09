import { cardSounds } from './cardSounds';

/** Persistent playback controls for the original garden string composition. */
export class GardenMusic {
  private context: AudioContext|null=null;
  private gain: GainNode|null=null;
  private source: AudioBufferSourceNode|null=null;
  private buffer: AudioBuffer|null=null;
  private button: HTMLButtonElement;
  private volume: HTMLInputElement;
  private status: HTMLElement;
  private level=.3;

  /** Mount music controls outside the frequently refreshed game interface.
   * @param root Application element containing the scene and game UI.
   */
  constructor(root:HTMLElement){
    const panel=document.createElement('aside');
    panel.className='garden-music';
    panel.setAttribute('aria-label','Garden music');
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

  /** Start or stop a seamless loop after an explicit browser audio gesture. */
  private async toggle():Promise<void>{
    if(this.source){
      this.source.stop();this.source.disconnect();this.source=null;
      this.button.textContent='♫ Music';this.button.setAttribute('aria-pressed','false');
      return;
    }
    this.button.disabled=true;
    this.status.textContent='Loading music…';
    try{
      this.context??=new AudioContext();
      await this.context.resume();
      if(!this.buffer){
        const response=await fetch('/audio/moon-gate.mp3');
        if(!response.ok)throw new Error('Music could not load. Try again.');
        this.buffer=await this.context.decodeAudioData(await response.arrayBuffer());
      }
      if(!this.gain){this.gain=this.context.createGain();this.gain.connect(this.context.destination);}
      this.gain.gain.setValueAtTime(this.level,this.context.currentTime);
      this.source=this.context.createBufferSource();
      this.source.buffer=this.buffer;this.source.loop=true;
      this.source.connect(this.gain);this.source.start();
      this.button.textContent='♫ Mute';this.button.setAttribute('aria-pressed','true');
      this.status.textContent='';
      this.button.title='Moon Gate · Original synthesized string composition';
    }catch{
      this.source?.disconnect();this.source=null;
      this.status.textContent='Music could not play. Try again.';
    }finally{this.button.disabled=false;}
  }

  /** Apply and remember the listener's chosen volume. */
  private setVolume():void{
    this.level=Number(this.volume.value)/100;
    if(this.context&&this.gain)this.gain.gain.setTargetAtTime(this.level,this.context.currentTime,.04);
    try{localStorage.setItem('tichu_music_volume',String(this.level));}catch{}
  }
}
