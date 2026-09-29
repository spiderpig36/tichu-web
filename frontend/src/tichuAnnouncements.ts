import { cardSounds } from './cardSounds';

/** Queue prominent public call announcements without blocking table controls. */
export class TichuAnnouncements {
  private host=document.createElement('div');
  private queue:{caller:string;grand:boolean}[]=[];
  private timer:ReturnType<typeof setTimeout>|null=null;

  /** Mount an accessible live announcement region outside the frequently replaced HUD. */
  constructor(){
    this.host.className='tichu-announcements';
    this.host.setAttribute('role','status');
    this.host.setAttribute('aria-live','polite');
    this.host.setAttribute('aria-atomic','true');
    document.body.append(this.host);
  }

  /** Announce a confirmed call once its public event arrives.
   * @param caller Viewer-relative identity of the caller.
   * @param grand Whether this is a 200-point Grand Tichu call.
   */
  announce(caller:string,grand:boolean):void {
    this.queue.push({caller,grand});
    if(this.timer===null)this.showNext();
  }

  /** Display the next queued call, including its distinct sound cue. */
  private showNext():void {
    const call=this.queue.shift();
    if(!call){this.host.replaceChildren();this.timer=null;return;}
    const banner=document.createElement('div');
    banner.className=`tichu-call-banner${call.grand?' grand-call':''}`;
    const caller=document.createElement('span');caller.className='call-caller';caller.textContent=`${call.caller} ${call.caller==='You'?'call':'calls'}`;
    const title=document.createElement('strong');title.textContent=call.grand?'GRAND TICHU!':'TICHU!';
    const stake=document.createElement('span');stake.className='call-stake';stake.textContent=`${call.grand?200:100} points at stake · must finish first`;
    banner.append(caller,title,stake);this.host.replaceChildren(banner);
    cardSounds.playCall(call.grand);
    this.timer=setTimeout(()=>this.showNext(),4200);
  }

  /** Cancel queued calls and clear the banner when leaving a table. */
  clear():void {
    if(this.timer!==null)clearTimeout(this.timer);
    this.timer=null;this.queue=[];this.host.replaceChildren();
  }

  /** Release the announcement region and its timer. */
  dispose():void {this.clear();this.host.remove();}
}
