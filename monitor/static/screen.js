"use strict";
const byId = id => document.getElementById(id);
const clock = new Intl.DateTimeFormat("en-GB", {timeZone:"Europe/Paris", timeStyle:"medium"});
const time = seconds => clock.format(new Date(seconds*1000));
const ms = value => value == null ? "—" : value >= 1000 ? (value/1000).toFixed(2)+" s" : value+" ms";
const euro = n => "€" + n.toFixed(3);
function el(tag, text, cls=""){
  const node=document.createElement(tag);
  node.className=cls;
  node.textContent=text;
  return node;
}
function row(item){
  const line=el("div","","row");
  const names={ok:"Pass",warning:"Slow",failed:"Failed",stale:"Stale",unmeasured:"Unmeasured"};
  line.append(el("strong",item.name),el("span",ms(item.ms),"ms"),el("span",names[item.state],"pill "+item.state));
  if(item.at) line.title="Last result "+time(item.at);
  return line;
}
function service(item){
  const detail=el("div","","details");
  const track=el("div","","track");
  const history=item.history || [];
  for(let i=history.length;i<30;i++) track.append(el("i",""));
  for(const sample of history){
    const bar=el("i","",sample.bad?"flagged":"passed");
    bar.title=ms(sample.ms);
    track.append(bar);
  }
  detail.append(track,el("span","p95 "+ms(item.p95)));
  return [row(item),detail];
}
function telemetry(data){
  const metrics=data.telemetry;
  byId("traffic").replaceChildren(...[
    ["login","Login"],["chat","Chat"],["web_confirm","Web confirmation"]
  ].map(([key,title])=>{
    const values=metrics?.[key];
    const tr=el("tr","");
    tr.append(...[title,values?.accepted,values?.rejected,values?.errors,ms(values?.p95)].map(v=>el("td",v??"—")));
    return tr;
  }));
  byId("traffic-note").textContent=metrics?"HTTP outcomes · Includes probes · Updated "+time(metrics.at):
    data.observing?"No recent local snapshot.":"Optional local observer is off.";
  const usage=metrics?.usage;
  const panel=byId("usage");
  panel.replaceChildren();
  if(!usage){
    panel.append(el("div","Unmeasured","value"),el("p",data.demo?"Scripted replies use no paid model calls.":"No recent application meter. Costs cannot be inferred from chat response times.","note"));
    return;
  }
  panel.append(el("div",euro(usage.reserved_eur)+" reserved","value"));
  if(usage.limit_eur!=null){
    const progress=el("progress","");
    progress.max=usage.limit_eur||1;
    progress.value=usage.reserved_eur;
    progress.setAttribute("aria-label","Budget reserved");
    panel.append(progress,el("p",euro(Math.max(0,usage.limit_eur-usage.reserved_eur))+" of "+euro(usage.limit_eur)+" available"));
  }
  panel.append(el("p",usage.calls+" attempts · Application estimate only. Check actual billing with the provider.","note"));
}
function paint(data){
  byId("body").hidden=false;
  byId("mode").textContent=data.demo?"Scripted demo":"Configured target";
  byId("mode").className=data.demo?"demo":"";
  byId("stamp").textContent="Updated "+time(data.at);
  byId("frequency").textContent="Every "+data.interval+" s";
  const checks=[...data.services,...data.chat];
  const failed=checks.filter(c=>c.state==="failed");
  const pending=data.services.some(s=>s.state==="unmeasured")||data.evaluating;
  const alerts=[...data.warnings];
  for(const check of checks){
    if(check.state==="stale") alerts.push(check.name+" needs a fresh result.");
    else if(check.hint) alerts.push(check.name+" · "+check.hint);
  }
  const notice=byId("notice");
  notice.className=failed.length?"bad":alerts.length?"warn":pending?"":"ok";
  notice.textContent=alerts.length?alerts.join("  "):pending?"Checks in progress…":
    data.demo?"Simulation running · Synthetic bank and scripted chat responses.":data.rounds?
    "All measured checks passed.":"Public checks passed. Guest chat evaluation is off.";
  byId("services").replaceChildren(...data.services.flatMap(service));
  byId("cases").replaceChildren(...data.chat.map(row));
  const results=data.chat.filter(c=>c.at);
  byId("score").textContent=results.length?data.chat.filter(c=>c.state==="ok").length+" / 4 passed":"Not evaluated";
  byId("rounds").textContent=(data.stopped?"Stopped · "+data.stopped:data.rounds?"Rounds "+data.completed+" / "+data.rounds:"Disabled by default")+
    (results.length?" · Last check "+time(Math.max(...results.map(c=>c.at))):"")+" · 60 s deadline";
  telemetry(data);
  byId("events").replaceChildren(...data.events.map(event=>{
    const line=el("div","","event");
    line.append(el("time",time(event.at)),el("strong",event.name),el("span",event.hint));
    return line;
  }));
  if(!data.events.length) byId("events").append(el("p","No changes in probe status recorded.","note"));
}
async function refresh(){
  if(byId("refresh").disabled) return;
  byId("refresh").disabled=true;
  try {
    const response=await fetch("/status",{cache:"no-store",signal:AbortSignal.timeout(5000)});
    if(!response.ok) throw new Error();
    paint(await response.json());
  } catch {
    byId("body").hidden=true;
    byId("notice").className="bad";
    byId("notice").textContent="Monitor disconnected. Waiting for fresh results.";
  } finally { byId("refresh").disabled=false; }
}
byId("refresh").onclick=refresh;
refresh();
setInterval(refresh,3000);
