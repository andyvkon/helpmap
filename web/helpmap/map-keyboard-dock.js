/* Distinguish an open mobile keyboard from page magnification/address bars.
 * Move the existing actions by layout only; never clone controls, block
 * clicks, persist location, or change browser zoom.
 */
(function(root){
  "use strict";
  const editable=el=>!!el && !el.disabled && !el.readOnly && (
    el.isContentEditable || el.matches?.("textarea,input:not([type]),input[type=text],input[type=search],input[type=email],input[type=tel],input[type=url],input[type=number],input[type=password]"));
  function geometry(v,layoutHeight,closedHeight,active,compact,wasDocked=false){
    if(!v||!compact||!Number.isFinite(v.height)||v.height<=0||!Number.isFinite(v.offsetTop))return null;
    if(Math.abs((Number.isFinite(v.scale)?v.scale:1)-1)>.045||Math.abs(v.offsetLeft||0)>4)return null;
    const reference=Math.max(layoutHeight,closedHeight||0);
    const loss=reference-v.height;
    // Soft keyboard reduction is substantially larger than ordinary browser chrome.
    if((!active&&!wasDocked)||loss<Math.max(wasDocked?90:120,reference*(wasDocked?.12:.16)))return null;
    return {top:v.offsetTop+5,height:Math.max(1,v.height-10)};
  }
  function install({drawer,content,compact=()=>true}={}){
    const doc=root.document,v=root.visualViewport;
    if(!doc||!v||!drawer||!content||!root.requestAnimationFrame)return null;
    let closedHeight=Math.max(root.innerHeight,v.height),width=root.innerWidth;
    let frame=0,docked=false,lastInput=null,lastHeight=null,pickerMode="",pointer=null,holdUntil=0,holdTimer=0;
    const now=()=>root.performance.now();
    function unhold(){
      holdUntil=0;pointer=null;
      if(holdTimer){root.clearTimeout(holdTimer);holdTimer=0;}
      schedule();
    }
    function holdFor(ms){
      holdUntil=now()+ms;
      if(holdTimer)root.clearTimeout(holdTimer);
      holdTimer=root.setTimeout(unhold,ms);
    }
    function ensureVisible(input){
      if(!input||!content.contains(input))return;
      const r=input.getBoundingClientRect(),c=content.getBoundingClientRect();
      if(r.bottom>c.bottom-8)content.scrollTop+=r.bottom-c.bottom+8;
      else if(r.top<c.top+8)content.scrollTop+=r.top-c.top-8;
    }
    // A geo autocomplete is a temporary, single-scroll keyboard task.
    // Do not move/clone the input or alter its normal picker listeners.
    function pickerFor(input){
      if(input?.getAttribute?.("aria-expanded")!=="true")return "";
      return input.id==="stateInput"?"state":input.id==="searchCity"?"city":"";
    }
    function setPicker(mode){
      if(mode===pickerMode)return false;
      pickerMode=mode;
      if(mode)drawer.dataset.keyboardPicker=mode;
      else delete drawer.dataset.keyboardPicker;
      drawer.classList.toggle("hm-keyboard-picker",!!mode);
      // Flow changes may leave the old scrollTop in an unrelated list.
      // Only reset on entering/changing the picker, not on each resize.
      if(mode)content.scrollTop=0;
      return true;
    }
    function undock(){
      if(!docked)return;
      docked=false;lastInput=null;lastHeight=null;setPicker("");
      drawer.classList.remove("hm-keyboard-docked");
      drawer.classList.remove("hm-keyboard-short");
      drawer.style.removeProperty("--hm-keyboard-top");
      drawer.style.removeProperty("--hm-keyboard-height");
    }
    function update(){
      frame=0;
      const active=editable(doc.activeElement)&&drawer.contains(doc.activeElement)?doc.activeElement:null;
      const scaled=Math.abs((v.scale||1)-1)>.045;
      if(Math.abs(root.innerWidth-width)>24){
        width=root.innerWidth;closedHeight=Math.max(root.innerHeight,v.height);
        unhold();
      }
      const allowed=compact()&&!scaled&&drawer.dataset.drawerPosition!=="peek"&&!drawer.classList.contains("hm-vv-docked");
      // Refresh the closed baseline only when focus and geometry have settled.
      if(!active&&!docked&&!scaled&&!pointer)closedHeight=Math.max(root.innerHeight,v.height);
      // Native focus can shift to a button on pointerdown. Freeze the old
      // geometry even during partial keyboard animation until the click ends.
      if(docked&&allowed&&now()<holdUntil&&!active)return;
      const g=geometry(v,root.innerHeight,closedHeight,active,allowed,docked);
      if(!g){
        // A pointerdown may blur an input before the matching click arrives.
        // Keep the existing hit-target geometry until that click/cancel ends.
        if(docked&&allowed&&now()<holdUntil)return;
        undock();return;
      }
      // Keyboard opening is often an animation with successive viewport
      // shrink events. An unchanged focused input can be clipped at a
      // later step even if it was already visible at the first dock.
      const changed=!docked||lastInput!==active;
      const shrank=lastHeight!==null&&g.height<lastHeight;
      docked=true;lastInput=active;lastHeight=g.height;
      drawer.style.setProperty("--hm-keyboard-top",g.top+"px");
      drawer.style.setProperty("--hm-keyboard-height",g.height+"px");
      drawer.classList.add("hm-keyboard-docked");
      drawer.classList.toggle("hm-keyboard-short",g.height<260);
      const pickerChanged=setPicker(pickerFor(active));
      if(changed||shrank||pickerChanged)ensureVisible(active);
    }
    function schedule(){if(!frame)frame=root.requestAnimationFrame(update);}
    function down(event){
      if(!event.isTrusted||!event.isPrimary||event.button!==0||!compact())return;
      const input=doc.activeElement;
      if(!editable(input)||!drawer.contains(input)){if(docked)holdFor(600);return;}
      pointer={input,id:event.pointerId,x:event.clientX,y:event.clientY,moved:false};
      if(docked)holdFor(600);
    }
    function move(event){
      if(pointer&&event.pointerId===pointer.id&&Math.hypot(event.clientX-pointer.x,event.clientY-pointer.y)>10)pointer.moved=true;
    }
    function up(event){
      if(!pointer||event.pointerId===pointer.id){if(docked)holdFor(400);else if(pointer)holdFor(400);}
    }
    function click(event){
      const start=pointer;
      if(!event.isTrusted||(!event.detail&&!event.pointerType)||!start||start.moved)return;
      // Keep the selected option's native click; the existing picker handler
      // may replace/remove the option during dispatch. Blur only afterwards.
      const target=event.target;
      const outside=!target.closest?.("input,textarea,select,[contenteditable=true],#stateDrop,#cityDrop,#clearSearch");
      root.setTimeout(()=>{
        if(outside&&doc.activeElement===start.input)start.input.blur();
        unhold();
      },0);
    }
    doc.addEventListener("pointerdown",down,true);
    doc.addEventListener("pointermove",move,true);
    doc.addEventListener("pointerup",up,true);
    doc.addEventListener("pointercancel",unhold,true);
    doc.addEventListener("click",click,true);
    // A newly typed query is a new list. Start at its first matches; ordinary
    // viewport events must never override intentional list scrolling.
    doc.addEventListener("input",event=>{
      if(pickerMode&&pickerFor(event.target)===pickerMode)content.scrollTop=0;
    });
    doc.addEventListener("focusin",schedule);
    doc.addEventListener("focusout",schedule);
    v.addEventListener("resize",schedule,{passive:true});
    v.addEventListener("scroll",schedule,{passive:true});
    root.addEventListener("resize",schedule,{passive:true});
    root.addEventListener("orientationchange",schedule,{passive:true});
    const observer=typeof root.MutationObserver==="function"?new root.MutationObserver(records=>{
      if(records.some(record=>record.target===drawer||
        ["stateInput","searchCity"].includes(record.target.id)))schedule();
    }):null;
    observer?.observe(drawer,{subtree:true,attributes:true,attributeFilter:["data-drawer-position","aria-expanded"]});
    update();
    return {refresh:schedule};
  }
  const api={geometry,install};
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.HelpMapKeyboardDock=api;
})(typeof window!=="undefined"?window:globalThis);
