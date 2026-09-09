import { ApiClient } from './api';
import { TableRenderer, cardImage } from './rendering/tableRenderer';
import { Action, GameState, PlayerKind, SessionData } from './types';

/** Escape user-visible values before inserting them into markup.
 * @param value Untrusted or dynamic text.
 * @returns HTML-safe text.
 */
function escape(value:unknown):string {return String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));}

/** Coordinate invitations, live snapshots and a persistent 3D playing surface. */
export class AppController {
  private api=new ApiClient();
  private session:SessionData|null=null;
  private state:GameState|null=null;
  private selected=new Set<number>();
  private renderer:TableRenderer|null=null;
  private ui:HTMLElement;
  private notice:HTMLElement;
  private noticeTimer:number|undefined;
  private busy=false;
  private polling=false;
  private modal:'wish'|'phoenix'|null=null;
  private wish:number|null=null;
  private screen:'home'|'create'|'join'='home';
  private invite=new URL(location.href).searchParams.get('join')??'';
  private signature='';

  /** Initialize the scene, restore this tab's seat and follow invitation URLs.
   * @param root Application root.
   */
  constructor(root:HTMLElement){
    root.innerHTML='<div id="scene"></div><div id="ui"></div><div id="notice" role="status" aria-live="polite"></div>';
    this.ui=root.querySelector('#ui')!;this.notice=root.querySelector('#notice')!;
    try{this.session=JSON.parse(sessionStorage.getItem('tichu_session')??'null');}catch{this.session=null;}
    if(this.invite&&!this.session)this.screen='join';
    try{this.renderer=new TableRenderer(root.querySelector('#scene')!,i=>this.toggle(i),()=>void this.play(),m=>this.message(m));}catch{this.message('WebGL could not start. Enable hardware acceleration and reload.');}
    this.ui.addEventListener('click',this.click);
    this.ui.addEventListener('submit',this.submit);
    window.addEventListener('keydown',this.keydown);
    this.render();void this.refresh();window.setInterval(()=>void this.refresh(),650);
  }

  /** Show a persistent error or brief informational message.
   * @param message Human-readable status.
   * @param duration Milliseconds before dismissal; zero keeps the message visible.
   */
  private message(message:string,duration=0):void{
    window.clearTimeout(this.noticeTimer);this.noticeTimer=undefined;
    this.notice.textContent=message;this.notice.hidden=!message;
    if(message&&duration>0)this.noticeTimer=window.setTimeout(()=>this.message(''),duration);
  }

  /** Fetch fresh state without overlapping requests or destroying the scene. */
  private async refresh():Promise<void>{
    if(!this.session||this.polling||this.busy)return;this.polling=true;const activeSession=this.session;
    try{
      const next=await this.api.getState(activeSession.gameId,activeSession.token);
      if(this.session!==activeSession)return;
      const oldHand=JSON.stringify(this.state?.players[this.state.player_idx].hand);
      if(oldHand!==JSON.stringify(next.players[next.player_idx].hand)||this.state?.phase!==next.phase){this.selected.clear();this.modal=null;}
      this.state=next;this.renderer?.setActive(next.phase!=='lobby');this.renderer?.update(next,this.selected);
      const signature=`${next.revision}:${next.phase}`;
      if(signature!==this.signature){this.signature=signature;this.render();}
    }catch(error){this.message(error instanceof Error?error.message:'Connection lost. Reconnecting…');}finally{this.polling=false;}
  }

  /** Persist only this tab's authenticated seat, allowing separate test tabs.
   * @param response Joined or created seat credentials.
   */
  private enter(response:{access_token:string;game_id:string;player_idx:number}):void{
    this.session={token:response.access_token,gameId:response.game_id,playerIdx:response.player_idx};
    sessionStorage.setItem('tichu_session',JSON.stringify(this.session));this.signature='';this.message('');history.replaceState(null,'',location.pathname);this.invite='';
  }

  /** Run a request with duplicate-submit protection and refresh afterwards.
   * @param task Network operation.
   */
  private async perform(task:()=>Promise<unknown>):Promise<void>{
    if(this.busy)return;this.busy=true;this.ui.setAttribute('aria-busy','true');
    try{await task();this.message('');}catch(error){this.message(error instanceof Error?error.message:'Request failed.');}
    finally{this.busy=false;this.ui.removeAttribute('aria-busy');await this.refresh();this.render();}
  }

  /** Submit a server decision using an optimistic state revision.
   * @param action Decision name.
   * @param argument Optional wish or Dragon recipient.
   * @param phoenixValue Optional resolved Phoenix combination value.
   */
  private async action(action:Action,argument:number|null=null,phoenixValue?:number):Promise<void>{
    if(!this.session||!this.state)return;
    const session=this.session;
    await this.perform(async()=>{
      await this.api.submitPlay(session.gameId,session.token,{action,argument,card_indices:Array.from(this.selected),revision:this.state!.revision,phoenix_value:phoenixValue});
      this.selected.clear();this.modal=null;
    });
  }

  /** Toggle a card while retaining exchange recipient order.
   * @param index Hand index selected in 3D or via keyboard.
   */
  private toggle(index:number):void{
    if(!this.state||this.busy)return;
    if(this.selected.has(index))this.selected.delete(index);
    else if(this.state.phase!=='push'||this.selected.size<3)this.selected.add(index);
    this.renderer?.update(this.state,this.selected);this.render();
  }

  /** Return server-approved interpretations for the selected cards.
   * @returns Matching legal interpretations.
   */
  private interpretations(){const selected=Array.from(this.selected).sort((a,b)=>a-b).join(',');return this.state?.play_interpretations.filter(p=>p.indices.join(',')===selected)??[];}

  /** Validate a play and ask for any necessary Mah Jong or Phoenix decision. */
  private async play():Promise<void>{
    if(!this.state||!this.interpretations().length||this.busy)return;
    const hand=this.state.players[this.state.player_idx].hand??[];
    if(Array.from(this.selected).some(i=>hand[i].value===1)){this.modal='wish';this.render();return;}
    this.wish=null;await this.resolvePhoenix();
  }

  /** Offer ambiguous Phoenix interpretations before sending a legal play. */
  private async resolvePhoenix():Promise<void>{
    const values=new Set(this.interpretations().map(p=>p.value));
    if(values.size>1){this.modal='phoenix';this.render();return;}
    await this.action('play',this.wish,this.interpretations()[0]?.value);
  }

  /** Dispatch form submissions without page navigation.
   * @param event Form event.
   */
  private submit=(event:Event):void=>{
    event.preventDefault();const form=event.target as HTMLFormElement;const data=new FormData(form);
    if(form.id==='create')void this.perform(async()=>{this.enter(await this.api.createGame(['human',...['1','2','3'].map(i=>String(data.get(`seat${i}`)) as PlayerKind)]));});
    if(form.id==='join')void this.perform(async()=>{const raw=String(data.get('code')).trim();let code=raw;try{code=new URL(raw).searchParams.get('join')??raw;}catch{}this.enter(await this.api.joinGame(code));});
  };

  /** Dispatch controls through a single persistent event listener.
   * @param event Click event.
   */
  private click=(event:MouseEvent):void=>{
    const button=(event.target as HTMLElement).closest<HTMLButtonElement>('button[data-action]');if(!button||button.disabled)return;
    const action=button.dataset.action!;
    if(action==='home'||action==='create'||action==='join'){this.screen=action;this.render();}
    else if(action==='start'&&this.session)void this.perform(()=>this.api.startGame(this.session!.gameId,this.session!.token));
    else if(action==='play')void this.play();
    else if(action==='push'&&this.session)void this.perform(async()=>{await this.api.submitPush(this.session!.gameId,this.session!.token,Array.from(this.selected));this.selected.clear();});
    else if(action==='wish'){this.wish=button.dataset.value==='none'?null:Number(button.dataset.value);void this.resolvePhoenix();}
    else if(action==='phoenix')void this.action('play',this.wish,Number(button.dataset.value));
    else if(action==='cancel'){this.modal=null;this.render();}
    else if(action==='dragon')void this.action('dragon',Number(button.dataset.value));
    else if(['pass','tichu','grand_tichu','decline_grand','next_round'].includes(action))void this.action(action as Action);
    else if(action==='look'){button.textContent=this.renderer?.toggleLook()?'Return to cards':'Look around';}
    else if(action==='reset'){this.renderer?.resetCamera();}
    else if(action==='card')this.toggle(Number(button.dataset.value));
    else if(action==='clear'){this.selected.clear();if(this.state)this.renderer?.update(this.state,this.selected);this.render();}
    else if(action==='copy'){void navigator.clipboard.writeText(this.shareLink()).then(()=>this.message('Invitation link copied.',2500),()=>this.message('Select and copy the invitation link above.'));}
    else if(action==='exit'){this.session=null;this.state=null;this.selected.clear();sessionStorage.removeItem('tichu_session');this.renderer?.resetSession();this.signature='';this.modal=null;this.message('');this.screen='home';this.render();}
  };

  /** Support keyboard play, pass and camera reset outside editable inputs.
   * @param event Keyboard event.
   */
  private keydown=(event:KeyboardEvent):void=>{
    if((event.target as HTMLElement).matches('input,select,textarea,button')||this.modal)return;
    if(event.code==='Enter'){event.preventDefault();void this.play();}
    if(event.code==='KeyP'&&this.state?.your_possible_actions.includes('pass'))void this.action('pass');
    if(event.code==='Escape')this.renderer?.resetCamera();
  };

  /** Build a share link without exposing any player's bearer token.
   * @returns Invitation URL.
   */
  private shareLink():string {const url=new URL(location.pathname,location.origin);url.searchParams.set('join',this.state?.activation_code??'');return url.href;}

  /** Label a seat relative to the local player.
   * @param seat Absolute seat index.
   * @returns Relative seat name.
   */
  private seat(seat:number):string{const me=this.state?.player_idx??0;return ['You','Right opponent','Your partner','Left opponent'][(seat-me+4)%4];}

  /** Render status and controls around the uninterrupted WebGL canvas. */
  private render():void{
    if(!this.session||!this.state){this.renderMenu();return;}
    const s=this.state;
    if(s.phase==='lobby'){
      this.ui.innerHTML=`<div class="lobby panel"><span class="eyebrow">THE GARDEN · LOBBY</span><h1>Your table</h1><p>Partners sit opposite one another.</p><div class="seats">${s.player_kinds.map((kind,i)=>`<div class="seat"><span class="seat-number">0${i+1}</span><div><strong>${this.seat(i)}</strong><small>${kind==='human'?(s.occupied_human_seats.includes(i)?'Seated':'Waiting for a friend'):(kind==='greedy'||kind==='minimax')?'Computer · strategic':'Computer · casual'}</small></div></div>`).join('')}</div>${s.activation_code?`<label class="share">Invite ${s.open_human_seats} more ${s.open_human_seats===1?'player':'players'}<input readonly value="${escape(this.shareLink())}"></label><button data-action="copy" class="secondary">Copy invitation link</button>`:'<p class="ready">All four seats are ready.</p>'}<button class="primary" data-action="start" ${s.can_start?'':'disabled'}>${s.player_idx===s.host_player_idx?'Start game':'Waiting for the host'}</button><button class="quiet" data-action="exit">Back to garden</button></div>`;return;
    }
    const hand=s.players[s.player_idx].hand??[];
    const actions=s.your_possible_actions;
    const phases:Record<string,string>={grand:'Eight cards. A big decision.',push:'A card for each player.',play:s.current_player_idx===s.player_idx?'Your turn':`${this.seat(s.current_player_idx)} is thinking`,dragon:'The Dragon wins the trick',round_end:'Round complete',ended:'Game complete'};
    this.ui.innerHTML=`<header class="hud"><div class="brand">TICHU<span>THE GARDEN</span></div><div class="score"><span>YOUR TEAM <b>${s.scores[s.player_idx%2]}</b></span><i>:</i><span>OPPONENTS <b>${s.scores[(s.player_idx+1)%2]}</b></span></div><div class="round">ROUND ${s.current_round}<button data-action="exit" class="quiet">Exit table</button></div></header>
      <div class="table-status"><span class="eyebrow">${phases[s.phase]}</span><h2 class="combination-label">${escape(this.combinationLabel())}</h2>${s.current_wish?`<p class="wish">Wish: ${this.rank(s.current_wish)} · must be fulfilled when possible</p>`:''}</div>
      <div class="opponent top">${this.playerBadge((s.player_idx+2)%4)}</div><div class="opponent left">${this.playerBadge((s.player_idx+3)%4)}</div><div class="opponent right">${this.playerBadge((s.player_idx+1)%4)}</div>
      <div class="camera-tools"><button data-action="look">Look around</button><button data-action="reset" aria-label="Reset camera">↺</button></div>
      ${s.phase==='grand'?`<section class="decision panel compact"><span class="eyebrow">BEFORE THE LAST SIX CARDS</span><h2>Grand Tichu?</h2><p>Bet 200 points that you will go out first.</p>${actions.includes('grand_tichu')?'<div class="button-row"><button class="primary" data-action="grand_tichu">Call Grand Tichu</button><button data-action="decline_grand">Continue</button></div>':`<p>Waiting for ${4-s.ready_players.length} ${4-s.ready_players.length===1?'player':'players'}…</p>`}</section>`:''}
      ${s.phase==='push'?`<section class="exchange panel compact"><h2>Send three cards</h2><p>Select in order: left opponent, partner, right opponent.</p><div class="exchange-slots">${[-1,2,1].map((offset,i)=>{const index=Array.from(this.selected)[i];return `<div><small>${this.seat((s.player_idx+offset+4)%4)}</small>${index!==undefined?`<img src="${cardImage(hand[index])}" alt="${escape(hand[index].label)}">`:`<span>${i+1}</span>`}</div>`;}).join('')}</div>${actions.includes('push')?`<div class="exchange-actions"><button class="primary" data-action="push" ${this.selected.size===3?'':'disabled'}>Send cards</button><button class="quiet" data-action="clear">Clear selection</button></div>`:'<p>Cards reserved. Waiting for the other players…</p>'}</section>`:''}
      ${s.phase==='dragon'?`<section class="decision panel compact"><span class="eyebrow">A GIFT TO YOUR OPPONENTS</span><h2>Give away the trick</h2>${actions.includes('dragon')?`<p>Choose who receives the Dragon and this trick’s points.</p><div class="button-row">${[1,3].map(offset=>`<button data-action="dragon" data-value="${(s.player_idx+offset)%4}">${this.seat((s.player_idx+offset)%4)}</button>`).join('')}</div>`:`<p>${this.seat(s.dragon_winner!)} is choosing a recipient.</p>`}</section>`:''}
      ${['round_end','ended'].includes(s.phase)?`<section class="decision panel compact"><span class="eyebrow">${s.phase==='ended'?'FINAL SCORE':'ROUND SCORE'}</span><h2>${s.phase==='ended'?(s.scores[s.player_idx%2]>s.scores[(s.player_idx+1)%2]?'Your team wins':'Your opponents win'):'A well-played round'}</h2><p>Your team ${s.last_round_scores[s.player_idx%2]>=0?'+':''}${s.last_round_scores[s.player_idx%2]} · Opponents ${s.last_round_scores[(s.player_idx+1)%2]>=0?'+':''}${s.last_round_scores[(s.player_idx+1)%2]}</p>${actions.includes('next_round')?'<button class="primary" data-action="next_round">Deal next round</button>':s.phase==='ended'?'<button class="primary" data-action="exit">Return to garden</button>':'<p>Waiting for the host to deal.</p>'}</section>`:''}
      <footer class="playbar"><div class="hand-info"><strong>${hand.length} cards in hand</strong><span>${this.selected.size} selected${this.interpretations().length?' · playable':''}</span></div><div class="button-row">${actions.includes('tichu')?'<button data-action="tichu" class="call">Call Tichu · 100</button>':''}${s.phase==='play'?`<button data-action="pass" ${actions.includes('pass')?'':'disabled'}>Pass</button><button data-action="play" class="primary" ${this.interpretations().length?'':'disabled'}>Play selected</button>`:''}</div><span class="hint">Tap cards · swipe up to play</span></footer>
      <details class="accessible-hand"><summary>Keyboard hand</summary><div>${hand.map((card,i)=>`<button data-action="card" data-value="${i}" aria-pressed="${this.selected.has(i)}">${escape(card.label)}</button>`).join('')}</div></details>
      ${this.modal?this.modalMarkup():''}`;
  }

  /** Describe the live combination using its rank and card count.
   * @returns Readable table combination.
   */
  private combinationLabel():string {
    const s=this.state!;
    if(!s.current_combination)return 'Table is clear · lead a combination';
    const kind=s.current_combination.split(' (')[0];
    const value=Number(s.current_combination.match(/Value: ([\d.]+)/)?.[1]??0);
    const rank=value===100?'Dragon':value===0?'Dog':value===1?'Mah Jong':value===1.5?'Phoenix (1½)':this.rank(Math.floor(value))+(value%1?'½':'');
    const names:Record<string,string>={SINGLE:rank,PAIR:`Pair of ${rank}s`,TRIPLE:`Three ${rank}s`,FULL_HOUSE:`Full house · ${rank}s high`,STAIR:`Consecutive pairs · ${rank} high`,STRAIGHT:`${s.current_play_cards.length}-card straight · ${rank} high`,BOMB:`Bomb · four ${rank}s`,STRAIGHT_BOMB:`${s.current_play_cards.length}-card straight bomb · ${rank} high`};
    return `${names[kind]??kind} · ${this.seat(s.current_play_player_idx??s.winning_player_idx)}`;
  }

  /** Render a player's turn and call status.
   * @param seat Seat index.
   * @returns Badge markup.
   */
  private playerBadge(seat:number):string{const s=this.state!,p=s.players[seat];return `<div class="player-badge ${s.current_player_idx===seat&&s.phase==='play'?'current':''}"><strong>${this.seat(seat)}</strong><span>${p.hand_count} cards${p.has_passed?' · passed':''}${p.grand_tichu_called?' · GRAND TICHU':p.tichu_called?' · TICHU':''}${s.player_rankings.includes(seat)?` · #${s.player_rankings.indexOf(seat)+1}`:''}</span></div>`;}

  /** Format a normal card rank.
   * @param rank Numeric rank.
   * @returns Readable rank.
   */
  private rank(rank:number):string{return ({11:'J',12:'Q',13:'K',14:'A'} as Record<number,string>)[rank]??String(rank);}

  /** Render the pending special-card decision.
   * @returns Modal markup.
   */
  private modalMarkup():string{return `<div class="modal-shade"><section class="panel modal" role="dialog" aria-modal="true" aria-label="${this.modal==='wish'?'Mah Jong wish':'Phoenix interpretation'}"><span class="eyebrow">${this.modal==='wish'?'THE MAH JONG':'THE PHOENIX'}</span><h2>${this.modal==='wish'?'Make a wish':'Choose your combination'}</h2>${this.modal==='wish'?`<p>The next player able to play this rank must do so.</p><div class="rank-grid">${Array.from({length:13},(_,i)=>`<button data-action="wish" data-value="${i+2}">${this.rank(i+2)}</button>`).join('')}</div><button data-action="wish" data-value="none">No wish</button>`:`<div class="choices">${this.interpretations().map(p=>`<button data-action="phoenix" data-value="${p.value}">${escape(p.label)}</button>`).join('')}</div>`}<button class="quiet" data-action="cancel">Cancel</button></section></div>`;}

  /** Render the garden's start, create and invitation entry screens. */
  private renderMenu():void{
    const title=this.screen==='home'?'A table for four.':this.screen==='create'?'Set your table.':'Take your seat.';
    this.ui.innerHTML=`<div class="menu panel"><span class="eyebrow">TICHU · THE GARDEN</span><h1>${title}</h1>${this.session?'<p>Reconnecting to your table…</p><button data-action="exit">Return to garden</button>':this.screen==='home'?'<p>Gather your partner and two opponents.<br>A quiet garden. A game of bold decisions.</p><button class="primary" data-action="create">Create a game</button><button data-action="join">Join with an invitation</button>':this.screen==='create'?`<form id="create"><p>You sit in seat 1. Your partner sits opposite.</p>${[1,2,3].map(i=>`<label>${['','Right opponent','Your partner','Left opponent'][i]}<select name="seat${i}"><option value="human">Friend · invite link</option><option value="random">Computer · casual</option><option value="greedy">Computer · strategic</option></select></label>`).join('')}<button class="primary" type="submit">Create table</button></form><button data-action="home" class="quiet">Back</button>`:`<form id="join"><p>Paste an invitation link or code.</p><label>Invitation<input name="code" required autocomplete="off" value="${escape(this.invite)}" placeholder="Paste your invitation"></label><button class="primary" type="submit">Join table</button></form><button data-action="home" class="quiet">Back</button>`}<div class="menu-foot">4 PLAYERS <span>·</span> 2 TEAMS <span>·</span> 1,000 POINTS</div></div><div class="garden-caption">THE GARDEN<span>Drag to explore</span></div>`;
  }
}
