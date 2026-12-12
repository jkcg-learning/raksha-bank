"use strict";
const $=id=>document.getElementById(id);
const text=(id,value)=>{$(id).textContent=value;};
const el=(tag,content,cls="")=>{
  const node=document.createElement(tag);
  node.className=cls;
  node.textContent=content;
  return node;
};
const clock=sec=>new Date(sec*1000).toLocaleTimeString("en-GB");
const stamp=sec=>new Date(sec*1000).toLocaleString("en-GB",{dateStyle:"medium",timeStyle:"short"});
const flag=s=>s.state==="failed"||s.state==="warning";
let onlyAlerts=false, rows=[], timer, expiryTimer;
const grant=location.hash.slice(1);
const valid=/^[a-zA-Z0-9_-]{43}$/.test(grant);
const copy=$("copy");
copy.onclick=async()=>{
  try{
    await navigator.clipboard.writeText(location.href);
    copy.querySelector("span").textContent="Link copied";
  }catch{copy.querySelector("span").textContent="Copy address bar URL";}
  setTimeout(()=>copy.querySelector("span").textContent="Copy team link",2500);
};
function filter(active){
  onlyAlerts=active;
  $("alerts").setAttribute("aria-pressed",String(active));
  $("all").setAttribute("aria-pressed",String(!active));
  for(const row of rows) row.hidden=active&&!row.matches(".attention");
  $("empty").hidden=rows.some(row=>!row.hidden);
}
$("all").onclick=()=>filter(false);
$("alerts").onclick=()=>filter(true);
function signals(items,idle){
  const labels={ok:idle?"Idle":"No matches",warning:"Review",failed:"Alert",partial:"Incomplete",info:"Recorded"};
  text("all","All "+items.length);
  text("alerts","Flagged "+items.filter(flag).length);
  items.sort((a,b)=>Number(flag(b))-Number(flag(a)));
  rows=items.map(s=>{
    let row=$("signal-"+s.id);
    if(!row){
      row=el("details","");
      row.id="signal-"+s.id;
      const title=el("summary","");
      title.append(el("span",s.name),el("b",""),el("span",""));
      row.append(title,el("p",s.description));
    }
    const label=row.querySelector("summary").lastElementChild;
    row.classList.toggle("attention",flag(s));
    row.querySelector("b").textContent=s.count;
    label.textContent=s.state==="ok"&&s.count?"Below limit":labels[s.state];
    label.className="pill "+s.state;
    return row;
  });
  const list=$("rows");
  for(const [i,row] of rows.entries()){
    if(list.children[i]!==row) list.insertBefore(row,list.children[i]||null);
  }
  filter(onlyAlerts);
}
function outcome(title,data){
  const counts=[data.accepted,data.rejected,data.errors];
  const total=counts.reduce((a,b)=>a+b,0);
  const card=el("div","","outcome");
  const head=el("div","","line");
  head.append(el("span",title),el("b",total));
  const track=el("div","","track");
  const ns="http://www.w3.org/2000/svg";
  const chart=document.createElementNS(ns,"svg");
  chart.setAttribute("aria-hidden","true");
  let offset=0;
  if(total) counts.forEach((value,i)=>{
    const part=document.createElementNS(ns,"rect");
    part.setAttribute("x",100*offset/total+"%");
    part.setAttribute("width",100*value/total+"%");
    part.setAttribute("height","100%");
    part.setAttribute("fill",["#148463","#eda953","#ce5843"][i]);
    chart.append(part);
    offset+=value;
  });
  track.append(chart);
  card.append(head,track,el("small",total?counts[0]+" accepted · "+counts[1]+" rejected · "+counts[2]+" errors":"No requests"));
  return card;
}
function status(label,cls,notice=""){
  text("live",label);
  $("live").className="pill "+cls;
  text("notice",notice);
  $("notice").hidden=!notice;
}
function clear(label,notice){
  $("view").hidden=true;
  copy.hidden=true;
  $("rows").replaceChildren();
  rows=[];
  text("last","");
  status(label,"warning",notice);
}
function render(data){
  const s=data.summary;
  if(!s){
    clear("Unavailable","Waiting for a fresh bank snapshot. The overview will retry automatically.");
    return;
  }
  const partial=data.state==="partial";
  status(partial?"Partial coverage":"Connected",partial?"partial":"ok",
    partial?"Some API workers are missing. Counts may be incomplete.":s.capped?"Heavy traffic. Totals cover up to 5,000 requests per worker.":"");
  $("view").hidden=false;
  copy.hidden=false;
  text("last","Snapshot · "+clock(s.at));
  text("expiry",stamp(data.expires)+" local time");
  text("workers",s.reporting+" of "+s.expected+" reporting");
  text("requests",s.requests.toLocaleString("en-GB"));
  text("latency",s.p95==null?"—":s.p95+" ms");
  text("errors",s.errors);
  const flagged=s.signals.filter(flag);
  const high=flagged.filter(r=>r.state==="failed").length;
  text("flagged",flagged.length+" / "+s.signals.length);
  $("flagged").classList.toggle("hot",flagged.length>0);
  text("breakdown",high+" alerts · "+(flagged.length-high)+" for review");
  signals(s.signals,!s.requests);
  $("services").replaceChildren(...data.services.map(check=>{
    const row=el("div","","line");
    row.append(el("span",check.name),el("small",check.ms+" ms"),el("span",check.ok?"Healthy":"Review","pill "+(check.ok?"ok":"warning")));
    return row;
  }));
  if(!data.services.length) $("services").append(el("p","Waiting for service checks","hint"));
  $("traffic").replaceChildren(outcome("Sign-ins",s.traffic.login),outcome("Chat",s.traffic.chat),outcome("Web confirmations",s.traffic.web_confirm));
}
function expired(){
  clearTimeout(timer);
  clear("Link expired","This team link has expired. Ask the deployment owner for a new one.");
}
async function refresh(){
  if(!valid){
    clear("Link required","Open the complete 24-hour team link shared by the deployment owner.");
    return;
  }
  try{
    const response=await fetch("/overview",{headers:{Authorization:"Bearer "+grant},credentials:"omit",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(6000)});
    if(response.status===410) return expired();
    if(response.status===403) return clear("Link unavailable","Check the full team link or ask the deployment owner for a new one.");
    if(!response.ok) throw Error();
    const data=await response.json();
    clearTimeout(expiryTimer);
    expiryTimer=setTimeout(expired,Math.max(0,data.expires-data.at)*1000);
    render(data);
  }catch{
    clear("Disconnected","No current measurements. Retrying in five seconds.");
  }
  timer=setTimeout(refresh,5000);
}
window.addEventListener("hashchange",()=>location.reload());
window.addEventListener("pageshow",event=>{if(event.persisted) location.reload();});
refresh();
