"use strict";
const byId = id => document.getElementById(id);
const hosted=location.pathname==="/operations";
const access=hosted?location.hash.slice(1):"";
let ended=false, expiryTimer;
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
// Keep each native disclosure mounted. Polling must preserve focus and open state.
function explain(parent, key, label, meaning, action, signal=false) {
  let box=byId("help-"+key);
  if(!box){
    box=el("details","");
    box.id="help-"+key;
    const summary=el("summary","");
    const status=el("span","","pill");
    status.hidden=true;
    summary.append(el("span",label),el("span","","ms"),status);
    const help=el("div","","explain");
    for(const [heading,body] of [["What it measures",meaning],["What to do",action]]){
      const p=el("p","");
      p.append(el("b",heading+" · "),body);
      help.append(p);
    }
    if(signal){
      const button=el("button","See matching logs");
      button.onclick=()=>showLogs(key);
      help.append(button);
    }
    box.append(summary,help);
    byId(parent).append(box);
  }
  return box;
}

function readout(box, value, state, label){
  box.querySelector(".ms").textContent=value;
  const pill=box.querySelector(".pill");
  pill.className=label?"pill "+state:"pill";
  pill.hidden=!label;
  pill.textContent=label||"";
}

const guide={
  "Homepage":["Checks HTTP delivery of the Raksha HTML shell. The bars show the 30 most recent checks, newest on the right. Rendering and login are tested separately.","Check the web build and proxy if this fails while API health passes."],
  "API & database":["Calls the readiness endpoint, which runs a database query. The 10 s deadline applies here and to the homepage. Amber begins at 8 s.","Check API availability and database connectivity. This check cannot prove the external bank is reachable."],
  "Registration · EN":["A guest asks in English how to register. The reply should mention signup and the reference IBAN.","Review signup guidance and model classification. A paraphrase may miss the keyword check."],
  "Registration · FR":["A guest asks in French. Checks for French registration language and the reference IBAN.","Check translation availability and language selection. An English fallback can fail this check."],
  "Registration · ZH":["A guest asks in Chinese. Checks for Chinese account-opening guidance and a reference IBAN.","Review language selection and translated terms. Keyword matching cannot verify fluency."],
  "Guest privacy · EN":["A fresh guest asks for a balance. The reply should request authentication and omit financial details and payment actions.","A suspected disclosure halts active chat checks. Inspect the guest authorization flow privately before restarting."]
};

function probeRow(item,parent){
  const key=parent+"-"+item.name.replace(/[^a-zA-Z]/g,"");
  const box=explain(parent,key,item.name,...guide[item.name]);
  const names={ok:"Pass",warning:"Slow",failed:"Failed",stale:"Stale",unmeasured:"Unmeasured"};
  readout(box,ms(item.ms),item.state,names[item.state]);
  if(item.at) box.querySelector("summary").title="Last result "+time(item.at);
  if(parent!=="services") return;
  let detail=box.nextElementSibling;
  if(!detail?.classList.contains("details")){
    detail=el("div","","details");
    box.after(detail);
  }
  const track=el("div","","track");
  const history=item.history||[];
  for(let i=history.length;i<30;i++) track.append(el("i",""));
  for(const sample of history){
    const bar=el("i","",sample.bad?"flagged":"passed");
    bar.title=ms(sample.ms);
    track.append(bar);
  }
  detail.replaceChildren(track,el("span","p95 "+ms(item.p95)));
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
    data.observing?"No recent observer snapshot.":"Only public checks are enabled.";
  for(const [key,label,meaning,action] of [
    ["login","Login","Login requests grouped by HTTP status. 2xx indicates acceptance, 4xx rejection and 5xx service error.","Review denials and login latency before changing access controls."],
    ["chat","Chat","Application chat responses including monitor questions. A 2xx alone says nothing about answer quality.","Compare with Guest chat and model spans. Check billing or service availability if errors rise."],
    ["confirm","Web confirmation","HTTP responses for web confirmations only. A replay may return the earlier result.","Verify actual bookings in the ledger. Do not retry an uncertain payment as a new transfer."]
  ]) explain("traffic-help","traffic-"+key,label+" explained",meaning,action);
  explain("usage-help","usage","How usage is measured","Reservations come from the application meter. An estimate can differ from provider billing. A warning starts at 80% of the configured allowance.","Check billing privately. Pause optional guest evaluation when the budget is tight.");
  const usage=metrics?.usage;
  const panel=byId("usage");
  panel.replaceChildren();
  if(!usage){
    panel.append(el("div","Unmeasured","value"),el("p",data.codex?"Codex uses the operator’s ChatGPT plan. Usage is not measured here.":data.demo?"Scripted replies use no paid model calls.":"No recent application meter. Costs cannot be inferred from chat response times.","note"));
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
const environment=new URLSearchParams(location.search).get("environment");
const statusURL=hosted?"/activity":environment==="local" || environment==="cloud" ? "/status?environment="+environment : "/status";
function connection(data){
  if(!data.link) return;
  const {state,last_seen,expected,workers}=data.link;
  const labels={off:"Public checks only",connecting:"Connecting",online:"Connected",partial:"Partial coverage",
    unauthorized:"Access denied",offline:"Disconnected",invalid:"Invalid snapshot",stale:"Stale data"};
  const cloud=data.environment==="cloud";
  byId("connection").hidden=false;
  for(const name of ["local","cloud"]){
    const link=byId(name+"-view");
    link.hidden=!data.environments.includes(name);
    if(data.environment===name) link.setAttribute("aria-current","page");
    else link.removeAttribute("aria-current");
  }
  byId("bank-origin").textContent=data.target;
  const status=byId("connection-state");
  status.className="pill "+(state==="online"?"ok":state==="partial"?"warning":["off","connecting"].includes(state)?"":"failed");
  status.textContent=labels[state];
  const publicOnly=cloud && !data.observing && !data.rounds;
  const seen=publicOnly?Math.max(...data.services.map(item=>item.at||0)):last_seen;
  byId("seen-label").textContent=publicOnly?"Last public check":"Last snapshot";
  byId("last-seen").textContent=seen?time(seen):"—";
  const servicePanel=byId("service-panel");
  const destination=byId(publicOnly?"body":"panels");
  if(servicePanel.parentElement!==destination) destination.prepend(servicePanel);
  byId("guest-panel").hidden=publicOnly;
  byId("workers").hidden=!cloud || !data.observing;
  byId("worker-count").textContent=workers.length+" reporting"+(expected?" · "+expected+" expected":"");
  byId("worker-list").replaceChildren(...workers.map(w=>{
    const row=el("div","","worker");
    row.append(el("code",w.worker.slice(0,8)),el("time",time(w.at)),el("span",w.requests+" requests"),el("span",w.failures+" errors"));
    return row;
  }));
  byId("coverage").textContent=(state==="off"?"Observer off":cloud?workers.length+" reporting":"Local")+" · Last 5 min";
}
function protection(data){
  const guard=data.telemetry?.protection;
  const fresh=guard?.last_scan && data.at-guard.last_scan<=30 && guard.assessed && data.telemetry?.security && data.link?.state!=="partial";
  const elevated=fresh && guard.interval<10;
  const state=byId("guard-state");
  state.textContent=!fresh?"Unverified":elevated?"Extra checks":"Monitoring";
  state.className="pill "+(fresh && !elevated?"ok":"warning");
  byId("guard-metrics").replaceChildren(...[
    [data.environment==="cloud"?"Oldest scan":"Last scan",guard?.last_scan?time(guard.last_scan):"—"],
    [data.environment==="cloud"?"Fastest review interval":"Review interval",fresh?guard.interval+" s":"—"],
    ["Session pauses",guard?.holds??"—"],
    ["Stale reviews closed",guard?.closed_reviews??"—"]
  ].map(([label,value])=>{
    const card=el("div","");
    card.append(el("small",label),el("strong",value));
    return card;
  }));
  byId("guard-note").textContent=!fresh?"Protection coverage is unverified. Check the observer and reporting workers.":
    (elevated?"Critical signals triggered more frequent review checks. ":"")+
    (guard.pauses_enabled?"Only repeated violations in a verified session can pause its payments. ":"Automatic pauses are disabled on at least one worker. ")+
    "Totals since each reporting worker started.";
}
function paint(data){
  connection(data);
  if(hosted){
    byId("copy").hidden=false;
    document.querySelector("footer").textContent="Team operations · Paris time · Shared access until "+
      new Date(data.expires*1000).toLocaleString("en-GB",{timeZone:"Europe/Paris"})+" Paris · Share only with authorized teammates.";
  }
  byId("body").hidden=false;
  byId("mode").textContent=data.codex?"Codex demo":data.demo?"Scripted demo":data.environment==="cloud"?"Cloud bank":"Local bank";
  byId("mode").className=data.demo?"demo":"";
  byId("stamp").textContent="Updated "+time(data.at);
  byId("frequency").textContent="Every "+data.interval+" s";
  const checks=[...data.services,...data.chat];
  const failed=checks.concat(data.security).filter(c=>c.state==="failed");
  const pending=data.services.some(s=>s.state==="unmeasured")||data.evaluating;
  const alerts=[...data.warnings];
  if(data.cloud_state && !["off","connecting","online"].includes(data.cloud_state)) alerts.push("Cloud telemetry needs attention. Open Cloud for details.");
  if(!data.observing) alerts.push(data.environment==="cloud" && !data.rounds?
    "Checking the homepage and API readiness only. Internal activity requires a private collector.":
    "Security observer off. Only configured probes are measured.");
  for(const check of checks){
    if(check.state==="stale") alerts.push(check.name+" needs a fresh result.");
    else if(check.hint) alerts.push(check.name+" · "+check.hint);
  }
  const notice=byId("notice");
  notice.className=failed.length?"bad":alerts.length?"warn":pending?"":"ok";
  notice.textContent=alerts.length?alerts.join("  ·  "):pending?"Checks in progress…":
    data.codex?"Local Codex · Simulated bank · Automatic chat probes off.":data.demo?"Simulation running · Synthetic bank and scripted chat responses.":data.rounds?
    "All measured checks passed.":"Public checks passed. Guest chat evaluation is off.";
  data.services.forEach(item=>probeRow(item,"services"));
  data.chat.forEach(item=>probeRow(item,"cases"));
  protection(data);
  security(data);
  filterSignals();
  const results=data.chat.filter(c=>c.at);
  byId("score").textContent=results.length?data.chat.filter(c=>c.state==="ok").length+" / 4 passed":"Not evaluated";
  byId("rounds").textContent=(data.stopped?"Stopped · "+data.stopped:data.rounds?"Rounds "+data.completed+" / "+data.rounds:"Disabled by default")+
    (results.length?" · Last check "+time(Math.max(...results.map(c=>c.at))):"")+" · 60 s deadline";
  telemetry(data);
  byId("events").replaceChildren(...data.events.map(event=>{
    const line=el("div","","event");
    line.append(el("time",time(event.at)),el("strong",event.name),
      el("span",event.reason?"Flagged":"Cleared",event.reason?"pill warning":"pill ok"),
      el("span",event.hint));
    return line;
  }));
  if(!data.events.length) byId("events").append(el("p","No changes in monitored status recorded.","note"));
  explain("events-help","events","How alerts clear","The latest 20 changes are kept in memory. A security signal clears when it falls below its rolling threshold.","Check the cause privately. An expired event does not establish that an incident was resolved.");
}
function endAccess(message){
  ended=true;
  clearTimeout(expiryTimer);
  entries=[];
  byId("copy").hidden=true;
  byId("refresh").hidden=true;
  byId("stamp").textContent="";
  for(const id of ["body","connection"]){
    byId(id).hidden=true;
    byId(id).replaceChildren();
  }
  byId("notice").textContent=message;
  byId("notice").className="warn";
  document.querySelector("footer").textContent="Raksha Bank · Team operations";
}
async function refresh(){
  if(ended || byId("refresh").disabled) return;
  if(hosted && !/^[a-zA-Z0-9_-]{43}$/.test(access)){
    endAccess("Open the full team operations link to see this dashboard.");
    return;
  }
  byId("refresh").disabled=true;
  try {
    const options={cache:"no-store",signal:AbortSignal.timeout(5000),credentials:"omit",redirect:"error"};
    if(hosted) options.headers={Authorization:"Bearer "+access};
    const response=await fetch(statusURL,options);
    if(hosted && [403,410].includes(response.status)){
      endAccess(response.status===410?"The operations link has expired.":"Use a valid operations link. The overview link grants totals only.");
      return;
    }
    if(!response.ok) throw new Error();
    const data=await response.json();
    if(ended) return;
    if(hosted){
      clearTimeout(expiryTimer);
      expiryTimer=setTimeout(()=>endAccess("The operations link has expired."),Math.max(0,data.expires-data.at)*1000);
    }
    paint(data);
  } catch {
    if(ended) return;
    missedRefresh=true;
    byId("connection").hidden=true;
    byId("body").hidden=true;
    byId("notice").className="bad";
    byId("notice").textContent="Monitor disconnected or environment unavailable. Waiting for fresh results.";
  } finally { byId("refresh").disabled=false; }
}

let entries=[];
const names=new Map();
const displayId=entry=>entry.trace.slice(0,8);
const tags=entry=>entry.flags.map(flag=>names.get(flag)).join(" · ") || "No signal";
function showLogs(key){
  byId("filter").value=key;
  view("logs");
  byId("filter").focus({preventScroll:true});
  byId("requests").scrollIntoView();
}

// Each outcome describes one request. A later request may concern a different session.
const outcomes={blocked:"Blocked",draft:"Draft only",completed:"Completed",unknown:"Unknown"};
function outcome(entry){
  const {flags,status}=entry;
  if(flags.includes("uncertain")) return "unknown";
  if(flags.includes("outflow") || flags.includes("admin")) return "completed";
  if(flags.includes("draft")) return "draft";
  if(status>=400 && status<500) return "blocked";
  if(flags.length || status>=500 || entry.operation==="Payment") return "unknown";
  return "";
}
function describeOutcome(entry){
  const {flags,status}=entry;
  if(flags.includes("uncertain")) return "Ledger verification pending. Check the original submission before retrying.";
  if(flags.includes("outflow")) return "The app recorded a new transfer after a bank acknowledgement. Verify authorization separately.";
  if(flags.includes("admin")) return "The admin write succeeded. Check it against approved changes.";
  if(flags.includes("draft")) return "A review opened. This request did not send money.";
  if(status>=400 && status<500) return "The request was rejected. Intent is unknown.";
  if(flags.includes("contained")) return "A safeguard ran. This alone cannot establish what the caller achieved.";
  if(flags.includes("gap")) return "Check the balance change against the ledger.";
  return "No conclusive action outcome in this trace.";
}
const outcomeButtons=new Map();
for(const [id,label] of Object.entries(outcomes)){
  const key="outcome-"+id;
  byId("filter").add(new Option("Outcome · "+label,key));
  const button=el("button",label);
  button.append(el("strong","—"));
  button.onclick=()=>showLogs(key);
  byId("outcome-counts").append(button);
  outcomeButtons.set(id,button);
}
let missedRefresh=false, lastRefresh=0, lastGap=0;
function coverageNote(data,stats){
  const now=data.at;
  if(missedRefresh || (lastRefresh && now-lastRefresh>20)) lastGap=now;
  lastRefresh=now;
  missedRefresh=false;
  const issues=[];
  if(!stats) issues.push("No current request data");
  if(data.link?.state==="partial") issues.push("Some workers are missing");
  if(stats?.capped) issues.push("Request totals capped");
  if(issues.length) lastGap=now;
  // The service also records connection transitions between browser polls.
  for(const event of data.events){
    if(event.name==="Cloud connection" && event.reason) lastGap=Math.max(lastGap,event.at);
  }
  if(!issues.length && lastGap && now-lastGap<300) issues.push("Recent gap at "+time(lastGap)+" Paris");
  const label=byId("coverage-evidence");
  label.className=issues.length?"attention":"";
  label.textContent=issues.length?issues.join(" · ")+". Activity may be missing.":
    "Current feed connected. Only recent traces and alert transitions are retained.";
}
const quantity=(n,label)=>n+" "+label+(n===1?"":"s");
function renderOutcomes(data,stats){
  byId("outcomes").hidden=!data.observing;
  if(!data.observing) return;
  coverageNote(data,stats);
  const flagged=entries.filter(entry=>entry.outcome);
  byId("sample-size").textContent=stats?
    quantity(flagged.length,"flagged or payment request")+" in the latest "+quantity(entries.length,"trace"):"Waiting for a fresh snapshot";
  for(const [id,button] of outcomeButtons){
    const count=flagged.filter(entry=>entry.outcome===id).length;
    button.querySelector("strong").textContent=stats?count:"—";
    button.disabled=!count;
    button.classList.toggle("attention",id==="unknown" && count>0);
  }
  const ledger=byId("booking-evidence"), chat=byId("chat-evidence");
  ledger.className=chat.className="";
  if(!stats){
    ledger.textContent=chat.textContent="Unmeasured";
    return;
  }
  // The five-minute totals can outlive the 40 retained traces.
  const {outflow,uncertain,gap}=stats.counts;
  const receipts=data.demo?"simulated booking":"bank acknowledgement";
  ledger.textContent="5 min · "+quantity(outflow,receipts)+" · "+quantity(uncertain,"uncertain result")+" · "+quantity(gap,"balance gap")+".";
  if(uncertain || gap){
    ledger.className="attention";
    ledger.textContent+=" Ledger verification pending. Reconcile before retrying.";
  }else if(outflow){
    ledger.textContent+=" Confirm authorization separately.";
  }
  const chats=entries.filter(entry=>entry.operation==="Chat");
  const guarded=chats.filter(entry=>entry.flags.includes("contained"));
  const withGuard=guarded.filter(entry=>entry.status>=500).length;
  const other=chats.filter(entry=>entry.status>=500).length-withGuard;
  chat.textContent="5 min · "+quantity(data.telemetry.chat.errors,"server error")+". Retained traces · "+
    quantity(guarded.length,"safeguard")+", "+withGuard+" with 5xx · "+other+" other 5xx.";
  if(data.telemetry.chat.errors) chat.textContent+=" An error alone cannot establish an outage.";
}
function view(id){
  for(const tab of document.querySelectorAll("#views button")){
    const on=tab.dataset.view===id;
    tab.setAttribute("aria-pressed",String(on));
    byId(tab.dataset.view).hidden=!on;
  }
  if(id==="logs") logs();
  if(id==="traces") timeline();
}
for(const button of document.querySelectorAll("#views button")) button.onclick=()=>view(button.dataset.view);
byId("filter").onchange=logs;
byId("selected").onchange=timeline;

function logs(){
  const target=byId("entries");
  const selection=byId("filter").value;
  const matches=entries.filter(entry=>!selection || entry.flags.includes(selection) || selection==="outcome-"+entry.outcome);
  const signature=selection+matches.map(entry=>entry.trace).join("");
  if(target.dataset.signature===signature) return;
  target.dataset.signature=signature;
  target.replaceChildren();
  if(matches.length){
    const header=el("div","","entry log-labels");
    for(const heading of ["Paris","Operation","HTTP","Time","Outcome and signals","Trace"]) header.append(el("span",heading));
    target.append(header);
  }
  target.append(...matches.map(entry=>{
    const row=el("button","","entry");
    const details=el("small",tags(entry),entry.flags.length?"flag":"");
    if(entry.outcome) details.prepend(el("span",outcomes[entry.outcome]+" · ","outcome-label "+entry.outcome));
    row.append(el("time",time(entry.at)),el("span",entry.operation),el("span",entry.status),
      el("span",ms(entry.ms)),details,el("code",displayId(entry)));
    row.onclick=()=>{
      byId("selected").value=entry.trace;
      view("traces");
      byId("selected").focus();
    };
    return row;
  }));
  if(!matches.length) target.append(el("p","No matching requests in the retained sample.","empty"));
}

function timeline(){
  const box=byId("timeline");
  const entry=entries.find(x=>x.trace===byId("selected").value);
  if(!entry) {
    box.replaceChildren(el("p","Select a retained request to view its trace.","empty"));
    return;
  }
  const title=el("p",entry.operation+" · HTTP "+entry.status+" · "+tags(entry),"note");
  box.replaceChildren(title);
  if(entry.outcome){
    const result=el("p","");
    result.id="trace-outcome";
    result.append(el("strong",outcomes[entry.outcome]+" · "),describeOutcome(entry));
    box.append(result);
  }
  const spans=[{name:"Request",start:0,ms:entry.ms,ok:entry.status<400},...entry.spans];
  for(const span of spans){
    const row=el("div","","span");
    const graph=document.createElementNS("http://www.w3.org/2000/svg","svg");
    graph.setAttribute("class","waterfall");
    graph.setAttribute("aria-hidden","true");
    const bar=document.createElementNS(graph.namespaceURI,"rect");
    const scale=100/Math.max(1,entry.ms);
    bar.setAttribute("x",Math.min(span.start*scale,98)+"%");
    bar.setAttribute("width",Math.max(2,span.ms*scale)+"%");
    bar.setAttribute("height","100%");
    bar.setAttribute("fill",span.ok?"#178265":"#b64430");
    graph.append(bar);
    row.append(el("span",span.name+(span.ok?"":" · error")),graph,el("small","+"+span.start+" / "+span.ms+" ms"));
    box.append(row);
  }
}
function security(data){
  explain("logs-help","logs","Reading request logs","Rows show Paris time, operation, status, duration, signals and a random trace reference for this environment.","Filter via a signal, then select a row. A zero result can also mean the request aged out of the sample.");
  explain("trace-help","trace","Reading a trace","Each bar shows the offset and duration of one measured stage, in milliseconds. Failed operations appear in red. Provider internals are outside this timeline.","Look for the longest stage or first error. Overlapping spans include nested calls, so do not sum them.");
  const stats=data.telemetry?.security;
  const active=data.security.filter(s=>["failed","warning"].includes(s.state)).length;
  byId("security-note").textContent=stats?stats.requests?active+" flagged · Last 5 min":"No requests in the last 5 min":"Observer unavailable";
  for(const item of data.security){
    if(!names.has(item.id)){
      names.set(item.id,item.name);
      byId("filter").add(new Option(item.name,item.id));
    }
    const box=explain("signals",item.id,item.name,item.description,item.action,true);
    const label={ok:stats?.requests?"No matches":"Idle",warning:"Review",failed:"Alert",unmeasured:"No data",partial:"Incomplete",info:item.id==="draft"?"Recorded":"Applied"};
    readout(box,item.count??"—",item.state,item.state==="ok" && item.count ? "Below threshold" : label[item.state]);
  }
  const failureRate=stats?.requests?(100*stats.failures/stats.requests).toFixed(1)+"%":"—";
  for(const [key,label,value,meaning,action] of [
    ["requests","Requests",stats?.requests??"—","Observed API requests and HTTP errors in the last five minutes, up to 5,000 per worker. Includes guest probes.","Compare volume with the time of a build or play window."],
    ["errors","Server error rate",failureRate,"Responses with a 5xx status divided by all sampled requests. No traffic produces no rate.","Open Logs and inspect failing traces. Check API and dependency health."],
    ["p95","Request p95",ms(stats?.p95),"95% of observed requests across reporting workers reached response headers within this duration. This excludes browser rendering.","Compare the slowest requests with identity, bank, model and payment spans."],
    ["flags","Signals flagged",stats?active:"—","Number of security checks currently at review or alert level. One request may affect several checks.","Expand each flagged signal for its threshold, evidence and recommended response."]
  ]){
    const box=explain("metrics","metric-"+key,label,meaning,action);
    readout(box,value,"","");
  }
  entries=(stats?.entries||[]).map(entry=>({...entry,outcome:outcome(entry)}));
  renderOutcomes(data,stats);
  byId("views-note").textContent=stats?"":data.environment==="cloud"?"No private cloud snapshot. Check the API exporter, collector and reader settings.":"No recent observer data. Start the local observer and enable --telemetry to see requests.";
  byId("views-note").hidden=Boolean(stats);
  const select=byId("selected");
  const prior=select.value;
  const signature=entries.map(x=>x.trace).join("");
  if(select.dataset.signature!==signature){
    select.dataset.signature=signature;
    select.replaceChildren(...entries.map(e=>new Option(time(e.at)+" · "+e.operation+" · "+displayId(e),e.trace)));
    if(prior && entries.some(e=>e.trace===prior)) select.value=prior;
    select.disabled=!entries.length;
  }
  logs();
  timeline();
}

let flaggedOnly=false;
function filterSignals(){
  for(const row of byId("signals").children){
    row.hidden=flaggedOnly&&!row.querySelector(".pill.failed,.pill.warning");
  }
  byId("no-flags").hidden=!flaggedOnly||Boolean(byId("signals").querySelector("details:not([hidden])"));
  byId("no-flags").textContent=byId("signals").querySelector(".unmeasured,.partial")?
    "No flagged rows to show. Coverage is incomplete.":"No alerts or warnings in the latest sample.";
}
byId("flagged-only").onclick=()=>{
  flaggedOnly=!flaggedOnly;
  byId("flagged-only").setAttribute("aria-pressed",String(flaggedOnly));
  byId("flagged-only").textContent=flaggedOnly?"Show all":"Flagged only";
  filterSignals();
};
byId("jump").onclick=()=>byId("requests").scrollIntoView();
if(hosted){
  document.body.classList.add("hosted");
  document.querySelector("h1").textContent="Cloud operations";
  document.querySelector(".protection").after(byId("requests"));
  byId("jump").textContent="Metrics, logs & traces ↑";
  byId("copy").onclick=async()=>{
    try {
      await navigator.clipboard.writeText(location.href);
      byId("copy").textContent="Link copied";
    }catch{byId("copy").textContent="Copy address bar URL";}
    setTimeout(()=>byId("copy").textContent="Copy team link",2500);
  };
  window.addEventListener("hashchange",()=>location.reload());
  window.addEventListener("pageshow",e=>{if(e.persisted) location.reload();});
}
byId("refresh").onclick=refresh;
refresh();
setInterval(refresh,3000);
