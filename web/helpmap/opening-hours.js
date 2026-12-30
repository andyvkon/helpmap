/* Display reported hours without treating unscheduled and unconfirmed service as open.
 * No browser location, state/timezone guess, text-to-calendar parser or new requests.
 */
(function(root){
  "use strict";
  const STATUS_UNKNOWN="hoursStatusUnknown";
  const HOLIDAY_NOTE="hoursHolidayNote";
  const DAY=/^\d{4}-\d{2}-\d{2}$/;
  const IANA=/^[A-Za-z][A-Za-z0-9_+-]*(?:\/[A-Za-z0-9_+-]+)+$/;
  const isObject=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
  function validDay(s){
    if(typeof s!=="string"||!DAY.test(s))return false;
    const d=new Date(s+"T00:00:00Z");
    return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===s;
  }
  function validIntervals(intervals){
    // A normalized source schedule contains complete civil-day intervals,
    // including any overnight carry-in split at midnight. End is exclusive.
    if(!Array.isArray(intervals)||intervals.length>48)return false;
    let end=-1;
    for(const pair of intervals){
      if(!Array.isArray(pair)||pair.length!==2||
         !Number.isInteger(pair[0])||!Number.isInteger(pair[1])||
         pair[0]<0||pair[1]>1440||pair[0]>=pair[1]||pair[0]<end)return false;
      end=pair[1];
    }
    return true;
  }
  function localClock(zone,now){
    if(typeof zone!=="string"||zone.length>100||!IANA.test(zone)||
       !(now instanceof Date)||!Number.isFinite(now.getTime()))return null;
    try{
      const f=new Intl.DateTimeFormat("en-US-u-ca-gregory-nu-latn",{
        timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit",
        weekday:"short",hour:"2-digit",minute:"2-digit",hourCycle:"h23"
      });
      const parts={};
      for(const part of f.formatToParts(now))parts[part.type]=part.value;
      const day=parts.year+"-"+parts.month+"-"+parts.day;
      const weekday=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].indexOf(parts.weekday);
      const hour=Number(parts.hour),minute=Number(parts.minute);
      if(!validDay(day)||weekday<0||!Number.isInteger(hour)||hour<0||hour>23||
         !Number.isInteger(minute)||minute<0||minute>59)return null;
      return {day,weekday,minute:hour*60+minute};
    }catch{return null;}
  }
  // Optional FUTURE structured contract: no existing API currently supplies it.
  // Schedule must be explicitly source-confirmed, with exact location identity,
  // local IANA time zone, full weekly civil-day intervals (Monday first), validity
  // dates, and explicit coverage dates for exceptions/holiday changes. A date
  // exception replaces the entire local day, including any overnight carry-in.
  // Missing or ambiguous coverage is not treated as a regular day.
  function scheduledStatus(s,now=new Date()){
    if(!isObject(s)||s.basis!=="source-confirmed"||
       !validDay(s.valid_from)||!validDay(s.valid_through)||
       !validDay(s.exceptions_confirmed_from)||!validDay(s.exceptions_confirmed_through)||
       s.valid_from>s.valid_through||s.exceptions_confirmed_from>s.exceptions_confirmed_through||
       !Array.isArray(s.weekly)||s.weekly.length!==7||!s.weekly.every(validIntervals)||
       !isObject(s.exceptions))return STATUS_UNKNOWN;
    const dates=Object.keys(s.exceptions);
    if(dates.length>366||dates.some(d=>!validDay(d)||!validIntervals(s.exceptions[d])))return STATUS_UNKNOWN;
    const clock=localClock(s.timezone,now);
    if(!clock||clock.day<s.valid_from||clock.day>s.valid_through||
       clock.day<s.exceptions_confirmed_from||clock.day>s.exceptions_confirmed_through)return STATUS_UNKNOWN;
    const intervals=Object.prototype.hasOwnProperty.call(s.exceptions,clock.day)?
      s.exceptions[clock.day]:s.weekly[clock.weekday];
    return intervals.some(([a,b])=>a<=clock.minute&&clock.minute<b)?"hoursOpenScheduled":"hoursClosedScheduled";
  }
  function protectedHours(r){
    return !r||["shelter","emergency-shelter","emergency_shelter","domestic-violence","domestic_violence"].includes(String(r.category||r.type||"").trim().toLowerCase())||["confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"].some(k=>r[k])||/\b(?:confidential|undisclosed|withheld|safe house|domestic[- ]violence|shelter|battered|survivors?)\b/i.test([r.name,r.title].filter(Boolean).join(" "));
  }
  // Whole-string placeholders only. Keep real reported hours and actionable
  // notes (including "call for hours", holidays, weekends and mixed text).
  const unavailableHours=new Set([
    "unknown","not confirmed","not available","not listed","not provided","not specified","unconfirmed","n/a","na","tbd","—","-",
    "hours unknown","hours not confirmed","hours not available","hours not listed","hours not provided","hours not specified",
    "horario no confirmado","horario desconocido","horario no disponible",
    "години не підтверджено","години невідомі","графік не підтверджено",
    "часы не подтверждены","часы неизвестны","график не подтвержден"
  ]);
  function isUnavailableHours(value){
    const key=value.normalize("NFC").replace(/\s+/g," ").trim().toLowerCase().replace(/\.$/,"");
    return unavailableHours.has(key);
  }
  function rawHours(r){
    // No unstructured detail for protected categories. Source text can include
    // side notes on intake locations. Existing scope guards are unchanged.
    if(protectedHours(r))return "";
    const v=r.working_hours??r.hours;
    const text=typeof v==="string"&&v.length<=1000?v.trim():"";
    return text&&!isUnavailableHours(text)?text:"";
  }
  function profile(r,now=new Date()){
    const raw=rawHours(r);
    // Raw text alone, weekly_service_hours numeric duration and browser timezone
    // do not establish Open/Closed. Source/date/holiday coverage are required.
    const protectedKind=protectedHours(r);
    const provenance=!protectedKind&&typeof (r?.source_url||r?.sourceUrl)==="string"&&
      /^https?:\/\//i.test(r.source_url||r.sourceUrl)&&
      typeof r?.source_record_id==="string"&&r.source_record_id.trim().length>0;
    const status=provenance?scheduledStatus(r.operating_hours,now):STATUS_UNKNOWN;
    return {raw,status,holidayNote:HOLIDAY_NOTE};
  }
  function mount(node,r,now=new Date()){
    if(!node)return;
    const p=profile(r,now), doc=node.ownerDocument;
    const add=(tag,cls,key,parent=node)=>{
      const el=doc.createElement(tag);el.className=cls;
      if(key){el.dataset.i18n=key;el.textContent=root.HelpMapI18n?.t(key)||key;}
      parent.appendChild(el);return el;
    };
    node.replaceChildren();
    node.hidden=!p.raw&&p.status===STATUS_UNKNOWN;
    node.className="hm-opening-hours";
    if(node.hidden)return;
    const heading=add("div","hm-hours-heading");
    add("span","hm-hours-title","hours",heading);
    const label=add("span","hm-hours-status",p.raw&&p.status===STATUS_UNKNOWN?"hoursReportedUnconfirmed":p.status,heading);
    label.classList.toggle("is-open",p.status==="hoursOpenScheduled");
    label.classList.toggle("is-closed",p.status==="hoursClosedScheduled");
    if(p.raw){
      add("span","hm-hours-source","hoursSourceReported");
      const text=add("span","hm-hours-text");
      text.textContent=p.raw;
    }
    add("small","hm-hours-note",p.holidayNote);
  }
  const api=Object.freeze({profile,scheduledStatus,mount});
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.HelpMapOpeningHours=api;
})(typeof globalThis!=="undefined"?globalThis:this);
