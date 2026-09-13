/** Keep scene and audio preferences in a single dismissible settings panel. */
export class SettingsMenu {
  readonly content:HTMLElement;
  private button:HTMLButtonElement;
  private panel:HTMLElement;

  /** Mount the settings button and a keyboard-accessible popover.
   * @param root Persistent application root receiving the controls.
   */
  constructor(root:HTMLElement){
    const host=document.createElement('div');
    host.className='settings-menu';
    host.innerHTML='<button type="button" class="settings-toggle" aria-label="Settings" aria-expanded="false" aria-controls="garden-settings">⚙ <span>Settings</span></button><section id="garden-settings" popover="auto" aria-label="Settings"><h2>Settings</h2><div class="settings-content"></div></section>';
    root.append(host);
    this.button=host.querySelector('button')!;
    this.panel=host.querySelector('section')!;
    this.content=host.querySelector('.settings-content')!;
    const accessibility=document.createElement('label');
    accessibility.className='keyboard-hand-setting';
    accessibility.innerHTML='<input type="checkbox">Keyboard hand';
    this.content.append(accessibility);
    const keyboard=accessibility.querySelector('input')!;
    try{keyboard.checked=localStorage.getItem('tichu_keyboard_hand')==='true';}catch{}
    root.classList.toggle('keyboard-hand-enabled',keyboard.checked);
    keyboard.addEventListener('change',()=>{
      root.classList.toggle('keyboard-hand-enabled',keyboard.checked);
      try{localStorage.setItem('tichu_keyboard_hand',String(keyboard.checked));}catch{}
    });
    this.button.popoverTargetElement=this.panel;
    this.panel.addEventListener('toggle',()=>this.button.setAttribute('aria-expanded',String(this.panel.matches(':popover-open'))));
    this.panel.addEventListener('keydown',event=>{
      if(event.key==='Escape'){
        event.stopPropagation();this.panel.hidePopover();this.button.focus();
      }
    });
  }
}
