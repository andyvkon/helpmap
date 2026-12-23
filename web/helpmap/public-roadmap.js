"use strict";
(()=>{
 const i18n=window.HelpMapI18n, buttons=[...document.querySelectorAll("[data-phase-filter]")],milestones=[...document.querySelectorAll("#developmentMilestones>li")],live=document.getElementById("roadmapCount");
 let selected="all";
 function update(){
  let count=0;
  for(const item of milestones){
   item.hidden=selected!=="all"&&item.dataset.phase!==selected;
   if(!item.hidden){item.dataset.side=count%2?"right":"left";count++;}
  }
  for(const b of buttons)b.setAttribute("aria-pressed",String(b.dataset.phaseFilter===selected));
  live.textContent=i18n.t("roadmapShowing",{count:i18n.number(count),total:i18n.number(milestones.length)});
 }
 for(const b of buttons)b.addEventListener("click",()=>{selected=b.dataset.phaseFilter;update();});
 document.addEventListener("helpmap:languagechange",update);update();
})();
