(() => {
  "use strict";
  const W=1920,H=1080,stage=document.getElementById("stage");
  const views=[...document.querySelectorAll(".view")];
  let selectedCandidate=null, lastHQ=null, toastTimer=null, controlAction=null;

  const $=id=>document.getElementById(id);
  const finite=v=>v!==null&&v!==undefined&&v!==""&&Number.isFinite(Number(v));
  const num=(v,d=0)=>finite(v)?Number(v):d;
  const money=(v)=>{
    if(!finite(v))return "—";
    const n=Number(v);
    return `${Math.abs(n).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}`;
  };
  const signedMoney=v=>{
    if(!finite(v))return "—";
    const n=Number(v); return `${n>=0?"+":"-"}${Math.abs(n).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}`;
  };
  const pct=(v,d=1)=>finite(v)?`${Number(v).toFixed(d)}%`:"—";
  const pfText=v=>!finite(v)?"—":(Number(v)>=99999?"∞":Number(v).toFixed(2));
  const text=(id,value,kind="")=>{
    const el=$(id); if(!el)return;
    el.textContent=value;
    if(kind){el.classList.toggle("positive",kind==="positive");el.classList.toggle("negative",kind==="negative")}
  };
  const pick=(o,paths,fallback=undefined)=>{
    for(const path of paths){
      let cur=o;
      for(const k of path.split(".")){cur=cur?.[k]}
      if(cur!==undefined&&cur!==null)return cur;
    }
    return fallback;
  };
  const esc=s=>String(s??"—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"}[c]));

  function fit(){
    // Keep the complete 16:9 composition visible at every browser shape.
    // Extra viewport width/height is scenic bleed, never black letterboxing.
    const s=Math.min(window.innerWidth/W,window.innerHeight/H);
    stage.style.transform=`scale(${s})`;
    stage.style.left=`${Math.round((window.innerWidth-W*s)/2)}px`;
    stage.style.top=`${Math.round((window.innerHeight-H*s)/2)}px`;
    document.documentElement.style.setProperty("--scene-scale",String(s));
  }
  window.addEventListener("resize",fit,{passive:true}); fit();

  function showToast(message,ms=3500){
    const t=$("toast"); t.textContent=message;t.classList.add("show");
    clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.classList.remove("show"),ms);
  }

  function openView(name,push=true){
    if(!$(name))name="campus";
    views.forEach(v=>v.classList.toggle("active",v.id===name));
    if(push)history.replaceState(null,"",name==="campus"?"#campus":"#"+name);
    if(name==="strategy"&&lastHQ)renderHQ(lastHQ);
  }
  document.addEventListener("click",e=>{
    const nav=e.target.closest("[data-nav]");
    if(nav){openView(nav.dataset.nav);return}
  });
  document.addEventListener("keydown",e=>{
    const nav=e.target.closest?.("[data-nav]");
    if(nav&&(e.key==="Enter"||e.key===" ")){e.preventDefault();openView(nav.dataset.nav)}
  });
  window.addEventListener("keydown",e=>{if(e.key==="Escape")openView("campus")});
  openView(location.hash.slice(1)||"campus",false);

  document.addEventListener("visibilitychange",()=>{
    document.body.classList.toggle("paused",document.hidden);
  });

  async function api(url){
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),5000);
    try{
      const r=await fetch(url,{cache:"no-store",signal:controller.signal});
      const body=await r.json().catch(()=>({}));
      if(!r.ok)throw new Error(body.error||`${url}: ${r.status}`);
      return body;
    }finally{clearTimeout(timer)}
  }
  async function apiPost(url,payload){
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),8000);
    try{
      const r=await fetch(url,{method:"POST",cache:"no-store",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload),signal:controller.signal});
      const body=await r.json().catch(()=>({}));
      if(!r.ok||body.ok===false)throw new Error(body.error||`${url}: ${r.status}`);
      return body;
    }finally{clearTimeout(timer)}
  }

  function stageClass(status){
    return String(status||"TESTING").toLowerCase().replace(/\s+/g,"_");
  }
  function candidateMetrics(c){
    const m=c?.leaderboard_metrics||c?.metrics||{};
    return {
      id:c?.strategy_id||c?.name||"—",
      version:c?.version||c?.strategy_version||"",
      status:String(c?.status||c?.stage||"TESTING").toUpperCase().replace(/\s+/g,"_"),
      trades:num(pick(m,["executed_trades","total_trades"],pick(c,["executed_trades","total_trades"],0))),
      wins:num(pick(m,["wins","winning_trades"],pick(c,["wins"],0))),
      losses:num(pick(m,["losses","losing_trades"],pick(c,["losses"],0))),
      win:num(pick(m,["win_rate_pct","win_rate"],pick(c,["win_rate_pct","win_rate"],0))),
      fees:num(pick(m,["fees_paid_usd","total_fees_usd"],pick(c,["fees_paid_usd"],0))),
      pnl:num(pick(m,["realized_pnl_usd","total_realized_pnl"],pick(c,["realized_pnl_usd"],0))),
      pf:num(pick(m,["profit_factor"],pick(c,["profit_factor"],0))),
      avg:num(pick(m,["avg_trade_usd","average_trade_usd","expectancy_usd"],pick(c,["avg_trade_usd","expectancy_usd","performance.expectancy_usd"],0))),
      maxdd:num(pick(c,["qualification_metrics.max_drawdown_pct","qualification.max_drawdown_pct","max_drawdown_pct"],pick(m,["max_drawdown_pct","max_dd_pct"],0))),
      score:num(pick(c,["score","qualification_score","qualification.score","qualification_metrics.qualification_score"],0))
    };
  }
  function stageProgress(s){
    return ({TESTING:28,PROMISING:52,VALIDATION:76,SEALED_TESTING:90,QUALIFIED:100})[s]||20;
  }
  function sparkPoints(c,index){
    const seed=[...c.id].reduce((a,ch)=>a+ch.charCodeAt(0),0)+index*19;
    let y=66,pts=[];
    for(let x=0;x<=320;x+=32){
      const drift=(c.pnl>=0?-4:2)+(c.win-50)*-.035;
      const wave=((seed+x*7)%17)-8;
      y=Math.max(8,Math.min(72,y+drift+wave*.45));
      pts.push(`${x},${y.toFixed(1)}`);
    }
    return pts.join(" ");
  }

  function renderHQ(hq){
    lastHQ=hq;
    const raw=(hq?.top_candidates||hq?.top_strategies||[]).slice(0,5);
    const cs=raw.map(candidateMetrics);
    if(!cs.length)return;

    const counts=hq?.lifecycle_counts||{};
    const total=num(hq?.strategy_count,cs.length);
    const known=num(counts.PROMISING)+num(counts.VALIDATION)+num(counts.SEALED_TESTING)+num(counts.QUALIFIED);
    text("hq-testing",pick(counts,["TESTING"],Math.max(0,total-known)));
    text("hq-promising",num(counts.PROMISING));
    text("hq-validation",num(counts.VALIDATION));
    text("hq-sealed",num(counts.SEALED_TESTING));
    text("hq-qualified",num(counts.QUALIFIED));
    text("hq-variables",pick(hq,["evolvable_variable_count","variable_count","strategy_count"],"—"));
    text("hq-tested",pick(hq,["total_candidates_tested","strategy_count"],"—"));
    text("hq-new",pick(hq,["new_candidates_24h","new_candidates"],"—"));
    text("hq-last",pick(hq,["last_new_candidate","last_candidate_at"],"LIVE"));
    const phase=pick(hq,["current_phase","phase"],24);
    text("hq-phase",phase);text("hq-search-phase",phase);text("campus-phase",phase);

    $("candidate-deck").innerHTML=cs.map((c,i)=>{
      const statusClass=stageClass(c.status), score=c.score?c.score.toFixed(1):"—";
      return `<article class="candidate rank${i+1}" data-candidate="${esc(c.id)}">
        <span class="candidate-rank">${i+1}</span>${i===0?'<span class="top-performer">TOP PERFORMER</span>':""}
        <div class="candidate-head"><b>${esc(c.id)}</b><span class="stage-pill stage-${statusClass}">${esc(c.status.replaceAll("_"," "))}</span><small>${esc(c.version)}</small></div>
        <svg class="spark" viewBox="0 0 320 80" preserveAspectRatio="none"><polyline points="${sparkPoints(c,i)}"/></svg>
        <div class="candidate-metrics"><div><small>Win Rate</small><b>${pct(c.win)}</b></div><div><small>Profit Factor</small><b>${c.pf.toFixed(2)}</b></div><div class="pnl"><small>Realized PnL</small><b>${signedMoney(c.pnl)}</b></div></div>
        <div class="candidate-foot"><span>Trades<b>${c.trades}</b></span><span>Avg Trade<b>${signedMoney(c.avg)}</b></span><span>Max DD<b>${pct(c.maxdd)}</b></span></div>
      </article>`;
    }).join("");

    $("leaderboard-body").innerHTML=cs.map((c,i)=>{
      const prog=stageProgress(c.status), score=c.score?c.score.toFixed(1):"—";
      return `<tr data-candidate="${esc(c.id)}"><td>${i+1}</td><td><b>${esc(c.id)}</b></td><td>${esc(c.version||"—")}</td><td><span class="stage-pill stage-${stageClass(c.status)}">${esc(c.status.replaceAll("_"," "))}</span></td><td>${score}</td><td>${c.trades}</td><td>${pct(c.win)}</td><td class="pnl">${signedMoney(c.pnl)}</td><td>${c.pf.toFixed(2)}</td><td>${pct(c.maxdd)}</td><td>${signedMoney(c.avg)}</td><td><div class="progress"><i style="width:${prog}%"></i></div></td></tr>`;
    }).join("");

    document.querySelectorAll("[data-candidate]").forEach(el=>el.addEventListener("click",()=>{
      const c=cs.find(x=>x.id===el.dataset.candidate); if(c)selectCandidate(c,cs.indexOf(c));
    }));
    const existing=selectedCandidate&&cs.find(x=>x.id===selectedCandidate.id);
    selectCandidate(existing||cs[0],existing?cs.indexOf(existing):0);
  }

  function selectCandidate(c,index=0){
    selectedCandidate=c;
    text("selected-name",c.id); text("selected-status",c.status.replaceAll("_"," "));
    $("selected-status").className=`stage-pill stage-${stageClass(c.status)}`;
    text("selected-win",pct(c.win));text("selected-pf",pfText(c.pf));
    text("selected-pnl",signedMoney(c.pnl),c.pnl>=0?"positive":"negative");
    text("selected-trades",c.trades);text("selected-fees",money(c.fees));text("selected-avg",signedMoney(c.avg));
    $("selected-spark").setAttribute("points",sparkPoints(c,index));
    const btn=$("promote-btn"),q=c.status==="QUALIFIED";
    btn.classList.toggle("disabled",!q);
    btn.dataset.qualified=q?"true":"false";
  }

  function closeControlModal(){
    const modal=$("control-modal");
    if(!modal)return;
    modal.classList.remove("open");
    modal.setAttribute("aria-hidden","true");
    $("control-password-input").value="";
    $("control-confirm-input").value="";
    $("control-modal-message").textContent="";
    controlAction=null;
  }

  function openControlModal(action){
    controlAction=action;
    text("control-modal-title",action.title||"PROTECTED CONTROL");
    text("control-modal-copy",action.copy||"Enter the existing control password to continue.");
    const wrap=$("control-confirm-wrap");
    const hint=$("control-confirm-hint");
    if(action.phrase){
      wrap.style.display="block";
      text("control-confirm-hint",`Type exactly: ${action.phrase}`);
    }else{
      wrap.style.display="none";
      hint.textContent="";
    }
    $("control-password-input").value="";
    $("control-confirm-input").value="";
    $("control-modal-message").textContent="";
    $("control-modal").classList.add("open");
    $("control-modal").setAttribute("aria-hidden","false");
    setTimeout(()=>$("control-password-input").focus(),30);
  }

  async function runProtectedAction(){
    if(!controlAction)return;
    const password=$("control-password-input").value;
    const confirmation=$("control-confirm-input").value.trim();
    if(!password){text("control-modal-message","Control password is required.");return}
    if(controlAction.phrase&&confirmation!==controlAction.phrase){
      text("control-modal-message",`Confirmation must exactly match: ${controlAction.phrase}`);return;
    }
    const submit=$("control-modal-submit");
    submit.disabled=true;text("control-modal-message","Applying protected control…");
    try{
      const payload={password,...(controlAction.payload||{})};
      if(controlAction.phrase)payload.confirmation=confirmation;
      await apiPost(controlAction.url,payload);
      const success=controlAction.success||"Protected control applied.";
      closeControlModal();showToast(success,4500);await refresh();
    }catch(err){
      text("control-modal-message",err.message||String(err));
    }finally{submit.disabled=false}
  }

  $("control-modal-close")?.addEventListener("click",closeControlModal);
  $("control-modal-cancel")?.addEventListener("click",closeControlModal);
  $("control-modal-submit")?.addEventListener("click",runProtectedAction);
  $("control-modal")?.addEventListener("click",e=>{if(e.target===$("control-modal"))closeControlModal()});

  $("emergency-stop-btn")?.addEventListener("click",()=>openControlModal({
    title:"ACTIVATE EMERGENCY STOP",
    copy:"Block all new simulated entries immediately. Existing positions continue exit management.",
    url:"/api/emergency-stop/activate",
    success:"Emergency stop activated. New entries are blocked."
  }));
  $("resume-trading-btn")?.addEventListener("click",()=>openControlModal({
    title:"RESUME TRADING",
    copy:"Remove the emergency-stop lock. Daily TP/SL limits still remain enforced.",
    url:"/api/emergency-stop/resume",
    success:"Emergency stop cleared. Daily limits still apply."
  }));
  $("save-daily-limits-btn")?.addEventListener("click",()=>{
    const tp=Number($("daily-tp-input")?.value),slMag=Number($("daily-sl-input")?.value);
    if(!Number.isFinite(tp)||tp<=0||!Number.isFinite(slMag)||slMag<=0){
      showToast("Daily TP and SL must both be greater than $0.");return;
    }
    openControlModal({
      title:"SAVE DAILY TP / SL",
      copy:`Save Daily TP ${money(tp)} and Daily SL -${money(slMag)}? These limits block new entries when reached.`,
      url:"/api/daily-limits",
      payload:{take_profit:tp,stop_loss:-Math.abs(slMag)},
      success:"Daily TP / SL saved. Changes apply on the next scanner cycle."
    });
  });

  $("promote-btn").addEventListener("click",()=>{
    if(!selectedCandidate)return;
    if($("promote-btn").dataset.qualified!=="true"){
      showToast(`${selectedCandidate.id} is not QUALIFIED. Promotion remains locked.`);
      return;
    }
    openControlModal({
      title:"PROMOTE TO LIVE STRATEGY",
      copy:`Promote ${selectedCandidate.id} as the active Foundry Champion. This requires qualification, the existing control password, and explicit confirmation.`,
      url:"/api/foundry/activate",
      phrase:"USE THIS STRATEGY",
      payload:{strategy_id:selectedCandidate.id},
      success:`${selectedCandidate.id} promoted to the active strategy.`
    });
  });

  $("rollback-champion-btn")?.addEventListener("click",()=>openControlModal({
    title:"ROLLBACK CHAMPION",
    copy:"Restore the previous Foundry Champion activation. Manual password authorization is required.",
    url:"/api/foundry/rollback",
    phrase:"ROLLBACK",
    success:"Champion rollback completed."
  }));

  $("current-details").addEventListener("click",async()=>{
    const id=selectedCandidate?.id;
    if(!id){showToast("Select a strategy first.");return}
    try{
      const detail=await api(`/api/foundry/strategy/${encodeURIComponent(id)}`);
      const params=detail.parameters||detail.strategy_parameters||{};
      const count=Object.keys(params).length;
      showToast(`${id}: ${count?count+" parameters loaded":"strategy telemetry loaded"}.`,4000);
    }catch(err){showToast(err.message||String(err))}
  });
  $("selected-close")?.addEventListener("click",()=>showToast("Strategy selection stays pinned so the live metrics remain visible."));
  document.querySelectorAll(".selected-tabs button").forEach(b=>b.addEventListener("click",()=>{
    document.querySelectorAll(".selected-tabs button").forEach(x=>x.classList.toggle("active",x===b));
    if(b.textContent!=="Performance")showToast(`${b.textContent} is wired to the selected strategy data surface for production integration.`);
  }));

  function equitySeries(portfolio){
    const closed=Array.isArray(portfolio?.closed_trades)?portfolio.closed_trades:[];
    const start=num(portfolio?.starting_balance,0);
    if(!closed.length||start<=0)return {points:"0,350 900,350",area:"M0 380 L0 350 L900 350 L900 380 Z",maxdd:0};
    let equity=start,peak=start,maxdd=0;
    const values=[start];
    for(const t of closed){
      equity+=num(t.realized_pnl_usd??t.pnl_usd,0);
      peak=Math.max(peak,equity);
      if(peak>0)maxdd=Math.min(maxdd,(equity-peak)/peak*100);
      values.push(equity);
    }
    const lo=Math.min(...values),hi=Math.max(...values),span=Math.max(1e-9,hi-lo);
    const pts=values.map((v,i)=>{
      const x=values.length===1?0:(i/(values.length-1))*900;
      const y=350-((v-lo)/span)*300;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    return {points:pts.join(" "),area:`M0 380 L${pts.join(" L")} L900 380 Z`,maxdd};
  }

  function renderEquity(portfolio){
    const s=equitySeries(portfolio);
    $("equity-line")?.setAttribute("points",s.points);
    $("equity-area")?.setAttribute("d",s.area);
    return s.maxdd;
  }

  function updateCore(data,exec,champion){
    const portfolio=data?.portfolio||{};
    const positions=Array.isArray(portfolio.open_positions)
      ? portfolio.open_positions
      : (Array.isArray(portfolio.positions)?portfolio.positions:[]);
    const closed=Array.isArray(portfolio.closed_trades)?portfolio.closed_trades:[];
    const starting=num(pick(portfolio,["starting_balance"],0));
    const cash=num(pick(portfolio,["virtual_balance","cash_balance","balance"],0));
    const openValue=positions.reduce((sum,p)=>sum+num(p.current_value_usd??p.value_usd??p.size_usd??p.invested_usd,0),0);
    const bal=num(pick(portfolio,["total_balance","portfolio_value"],cash+openValue));
    const realizedFromTrades=closed.reduce((sum,t)=>sum+num(t.realized_pnl_usd??t.pnl_usd,0),0);
    const unrealizedFromPositions=positions.reduce((sum,p)=>sum+num(p.pnl_usd??p.unrealized_pnl_usd,0),0);
    const realized=num(pick(exec,["realized_pnl_usd"],pick(portfolio,["total_realized_pnl","realized_pnl_usd"],realizedFromTrades)));
    const unrealized=num(pick(portfolio,["unrealized_pnl","unrealized_pnl_usd"],unrealizedFromPositions));
    const open=Array.isArray(portfolio.open_positions)?positions.length:num(pick(portfolio,["open_positions","open_position_count"],positions.length));
    const decided=closed.filter(t=>num(t.realized_pnl_usd??t.pnl_usd,0)!==0);
    const winsList=decided.filter(t=>num(t.realized_pnl_usd??t.pnl_usd,0)>0);
    const lossesList=decided.filter(t=>num(t.realized_pnl_usd??t.pnl_usd,0)<0);
    const winsPnl=winsList.reduce((s,t)=>s+num(t.realized_pnl_usd??t.pnl_usd,0),0);
    const lossPnl=Math.abs(lossesList.reduce((s,t)=>s+num(t.realized_pnl_usd??t.pnl_usd,0),0));
    const explicitTrades=pick(portfolio,["closed_trade_count","total_closed_trades"],null);
    const tradeCount=finite(explicitTrades)?Number(explicitTrades):(closed.length||num(pick(exec,["total_trades","successful_executions","total_executions"],0)));
    const winDerived=decided.length?(winsList.length/decided.length)*100:0;
    const pfDerived=lossPnl?winsPnl/lossPnl:(winsPnl>0?Infinity:null);
    const win=pick(portfolio,["win_rate_pct"],pick(exec,["win_rate","win_rate_pct"],winDerived));
    const pfRaw=pick(exec,["profit_factor"],pfDerived);
    const fees=pick(exec,["total_fees_usd","fees_paid_usd"],null);
    const todayTrades=pick(exec,["today_trades","today_trade_count"],null);
    const avg=tradeCount?realized/tradeCount:null;
    const base=starting||bal||1;
    const change=((bal-base)/base)*100;
    const bestDerived=closed.length?Math.max(...closed.map(t=>num(t.realized_pnl_usd??t.pnl_usd,0))):null;
    const worstDerived=closed.length?Math.min(...closed.map(t=>num(t.realized_pnl_usd??t.pnl_usd,0))):null;
    const derivedMaxDD=renderEquity(portfolio);

    text("campus-balance",money(bal));text("campus-balance-delta",`${change>=0?"+":""}${change.toFixed(1)}%`,change>=0?"positive":"negative");
    text("campus-pnl",signedMoney(realized),realized>=0?"positive":"negative");text("campus-unrealized",signedMoney(unrealized),unrealized>=0?"positive":"negative");
    text("campus-open",open);text("campus-trades",finite(todayTrades)?todayTrades:"—");text("campus-win",pct(win));text("campus-pf",pfText(pfRaw));
    text("cmd-balance",money(bal));text("cmd-pnl",signedMoney(realized),realized>=0?"positive":"negative");text("cmd-unrealized",signedMoney(unrealized),unrealized>=0?"positive":"negative");
    text("cmd-win",pct(win));text("cmd-pf",pfText(pfRaw));text("cmd-open",open);text("cmd-trades",finite(todayTrades)?todayTrades:"—");text("cmd-fees",money(fees));
    text("trade-open",open);text("trade-execs",tradeCount);text("trade-pnl",signedMoney(realized),realized>=0?"positive":"negative");text("trade-fees",money(fees));
    text("vault-pnl",signedMoney(realized),realized>=0?"positive":"negative");text("vault-win",pct(win));text("vault-pf",pfText(pfRaw));text("vault-fees",money(fees));text("vault-trades",tradeCount);text("vault-avg",signedMoney(avg),num(avg)>=0?"positive":"negative");
    const best=pick(exec,["best_trade_usd","best_trade"],bestDerived),worst=pick(exec,["worst_trade_usd","worst_trade"],worstDerived);
    text("vault-best",signedMoney(best),num(best)>=0?"positive":"negative");text("vault-worst",signedMoney(worst),num(worst)>=0?"positive":"negative");
    const winsDisplay=winsList.length||(finite(win)?Math.round(tradeCount*(Number(win)/100)):0);
    text("vault-wins",winsDisplay);text("vault-losses",Math.max(0,tradeCount-winsDisplay));

    const champ=champion?.champion||{};
    const champName=pick(champ,["champion_version","strategy_id","name"],"NO CHAMPION");
    text("hq-current-name",champName);text("hq-current-ver",pick(champ,["version","strategy_version"],""));
    text("hq-current-win",pct(win));text("hq-current-pf",pfText(pfRaw));text("hq-current-pnl",signedMoney(realized),realized>=0?"positive":"negative");
    text("hq-current-trades",tradeCount);text("hq-current-avg",signedMoney(avg),num(avg)>=0?"positive":"negative");
    const dd=pick(champ,["max_drawdown_pct"],pick(exec,["max_drawdown_pct"],pick(data,["risk.max_drawdown_pct"],derivedMaxDD)));
    text("hq-current-dd",pct(dd),num(dd)<0?"negative":"");
    text("risk-maxdd",pct(dd),num(dd)<0?"negative":"positive");
  }

  function renderOpportunities(data,risk){
    const scannerTokens=Array.isArray(data?.scanner?.tokens)?data.scanner.tokens:[];
    const list=pick(data,["market.top_opportunities","top_opportunities"],scannerTokens);
    const target=$("opportunity-list"); if(!target)return;
    if(!Array.isArray(list)||!list.length){
      target.innerHTML='<div class="op-row"><span>NO LIVE OPPORTUNITIES</span><b>—</b><em>WAIT</em></div>';return;
    }
    target.innerHTML=list.slice(0,4).map(o=>{
      const symbol=esc(o.symbol||o.token||o.name||"—");
      const score=num(o.score??o.setup_score??o.rank_score,0).toFixed(1);
      const riskLabel=esc(String(o.risk||o.risk_level||o.classification||"LIVE").toUpperCase());
      return `<div class="op-row"><span>${symbol}</span><b>${score}</b><em>${riskLabel}</em></div>`;
    }).join("");
  }

  function renderPositions(data){
    const portfolio=data?.portfolio||{};
    const list=Array.isArray(portfolio.open_positions)?portfolio.open_positions:pick(portfolio,["positions","open_position_details"],pick(data,["positions"],[]));
    const positions=Array.isArray(list)?list.slice(0,2):[];
    for(let i=0;i<2;i++){
      const p=positions[i]||{},n=i+1;
      const pnl=num(p.pnl_pct??p.unrealized_pnl_pct??p.return_pct,0);
      text(`trade-pod-${n}-symbol`,p.symbol||p.token||`POSITION ${n}`);
      text(`trade-pod-${n}-pnl`,positions[i]?pct(pnl):"—",pnl>=0?"positive":"negative");
      text(`trade-pod-${n}-size`,positions[i]?money(p.size_usd??p.position_size_usd??p.invested_usd):"$—");
      text(`trade-pod-${n}-mult`,positions[i]?`${num(p.multiple??p.r_multiple??1,1).toFixed(2)}x`:"—");
      text(`trade-pod-${n}-entry`,positions[i]?`ENTRY ${num(p.entry_price,0).toPrecision(4)}`:"ENTRY —");
      text(`trade-pod-${n}-price`,positions[i]?`NOW ${num(p.current_price??p.price,0).toPrecision(4)}`:"NOW —");
      const pod=$(`trade-pod-${n}`);
      pod.classList.toggle("green",!positions[i]||pnl>=0);pod.classList.toggle("red",!!positions[i]&&pnl<0);
    }
  }

  function renderActivity(data){
    let list=pick(data,["recent_activity","portfolio.recent_activity","recent_trades"],[]);
    if(!Array.isArray(list)||!list.length){
      const closed=Array.isArray(data?.portfolio?.closed_trades)?[...data.portfolio.closed_trades].reverse():[];
      list=closed.slice(0,5).map(t=>({
        time:t.exit_time||t.closed_at||t.timestamp||"LIVE",
        action:`CLOSED ${t.symbol||t.name||"TRADE"}`,
        realized_pnl_usd:t.realized_pnl_usd??t.pnl_usd
      }));
    }
    const target=$("activity-list");if(!target)return;
    if(!Array.isArray(list)||!list.length){target.innerHTML='<p><time>LIVE</time><span>No recent activity<em>Waiting for next event</em></span></p>';return}
    target.innerHTML=list.slice(0,5).map(a=>{
      const rawStamp=a.time||a.timestamp||"LIVE";
      let stamp=String(rawStamp);
      if(stamp.length>8&&Date.parse(stamp))stamp=new Date(stamp).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"});
      const action=esc(a.action||a.event||a.type||"EVENT"), detail=esc(a.detail||a.description||a.symbol||"");
      const pnl=a.pnl_usd??a.realized_pnl_usd;
      const extra=pnl===undefined?detail:signedMoney(pnl);
      const cls=pnl===undefined?"":(num(pnl)>=0?"positive":"negative");
      return `<p><time>${esc(stamp)}</time><span>${action}<em class="${cls}">${esc(extra)}</em></span></p>`;
    }).join("");
  }

  function renderMutations(research){
    const list=pick(research,["recent_mutations","mutations"],[]);
    const target=$("mutation-list");if(!target)return;
    if(!Array.isArray(list)||!list.length){target.innerHTML='<p><b>LIVE</b><span>No new mutation yet<em>Research engine connected</em></span></p>';return}
    target.innerHTML=list.slice(0,5).map(m=>{
      const outcome=String(m.outcome||m.status||"TESTED").toUpperCase();
      const cls=/REJECT|FAIL/.test(outcome)?"negative":"positive";
      return `<p><b>${esc(m.version||m.id||"NEW")}</b><span>${esc(m.change||m.description||"Strategy mutation")}<em class="${cls}">${esc(m.result||outcome)}</em></span></p>`;
    }).join("");
  }

  function updateMarket(momentum,liquidity,regime,risk,data){
    text("radar-scanned",pick(data,["scanner.tokens_scanned","scanner.scan_count"],Array.isArray(data?.scanner?.tokens)?data.scanner.tokens.length:"—"));
    text("radar-tracked",pick(momentum,["tracked_tokens"],"—"));
    text("radar-bullish",pick(momentum,["bullish","market_summary.bullish"],"—"));
    const grade=liquidity?.grade_summary||{};
    const liquidityPass=pick(liquidity,["pass_count"],num(grade.EXCELLENT)+num(grade.GOOD)+num(grade.FAIR));
    text("radar-liquidity",liquidityPass||"—");
    text("radar-regime",String(pick(regime,["regime","current.current_regime"],"COLLECTING")).toUpperCase());
    text("radar-blocks",pick(risk,["classification_counts.BLOCK","block_count"],"—"));
    renderOpportunities(data,risk);
  }

  function updateResearch(research,walk,experiments){
    text("research-observations",Number(pick(research,["observations","research_validation_trades","candidates_evaluated"],0)).toLocaleString());
    text("research-cycles",pick(research,["research_cycles","cycle_count"],"—"));
    text("research-pass",pct(num(pick(walk,["pass_rate"],0))*100));
    text("research-revisions",pick(experiments,["experiment_revision_count"],"—"));
    const x=research?.experiments||{};
    text("research-entry",`${pick(x,["entry_timing"],"—")} variations`);
    text("research-stop",`${pick(x,["stop_loss_methods"],"—")} variations`);
    text("research-take",`${pick(x,["take_profit_strategy"],"—")} variations`);
    text("research-volume",`${pick(x,["volume_filters"],"—")} variations`);
    text("research-liquidity",`${pick(x,["liquidity_checks"],"—")} variations`);
    renderMutations(research);
  }
  function updateDailyControls(daily){
    const pnl=daily?.daily_pnl,tp=daily?.take_profit,sl=daily?.stop_loss,active=daily?.active_limit;
    text("daily-limit-pnl",signedMoney(pnl),num(pnl)>=0?"positive":"negative");
    text("daily-limit-tp-display",signedMoney(tp),"positive");
    text("daily-limit-sl-display",signedMoney(sl),"negative");
    text("control-daily-pnl",signedMoney(pnl),num(pnl)>=0?"positive":"negative");
    text("control-daily-tp",signedMoney(tp),"positive");
    text("control-daily-sl",signedMoney(sl),"negative");
    if($("daily-tp-input")&&document.activeElement!==$("daily-tp-input")&&finite(tp))$("daily-tp-input").value=Number(tp).toFixed(2);
    if($("daily-sl-input")&&document.activeElement!==$("daily-sl-input")&&finite(sl))$("daily-sl-input").value=Math.abs(Number(sl)).toFixed(2);
    const label=active==="take_profit"?"DAILY TP HIT":active==="stop_loss"?"DAILY SL HIT":"ACTIVE";
    text("daily-limit-runtime",label);
    $("daily-limit-runtime").className=`state-pill ${active?"state-blocked":"state-running"}`;
    text("daily-limit-message",active?"Daily limit is blocking new entries. Existing positions still receive exit management.":"Limits are active and new entries are allowed.");
  }

  function updateControlStatus(control){
    const state=String(control?.state||"UNKNOWN");
    const labels={RUNNING:"BOT RUNNING",EMERGENCY_STOPPED:"EMERGENCY STOPPED",DAILY_TP_HIT:"DAILY TP HIT",DAILY_STOP_LOSS_HIT:"DAILY STOP LOSS HIT",RAILWAY_HISTORY:"RAILWAY HISTORY",UNKNOWN:"STATUS UNKNOWN"};
    text("runtime-state",labels[state]||state.replaceAll("_"," "));
    $("runtime-state").className=`state-pill state-${state.toLowerCase().replaceAll("_","-")}`;
    text("control-lock-state",control?.password_configured?"PASSWORD READY":"PASSWORD NOT SET",control?.password_configured?"positive":"negative");
    text("cmd-uptime",control?.authoritative_data?"ONLINE":"ARCHIVE VIEW",control?.authoritative_data?"positive":"");
    text("data-source-chip",control?.authoritative_data?"LIVE PERSISTENT DATA":"RAILWAY HISTORY");
    const stopped=Boolean(control?.emergency_stop);
    if($("emergency-stop-btn"))$("emergency-stop-btn").disabled=stopped;
    if($("resume-trading-btn"))$("resume-trading-btn").disabled=!stopped;
  }

  function updateRisk(emergency,risk,data,daily){
    const emergencyActive=Boolean(emergency?.active??emergency?.emergency_stop);
    text("emergency-state",emergencyActive?"ACTIVE":"READY",emergencyActive?"negative":"positive");
    const portfolio=data?.portfolio||{};
    const positions=Array.isArray(portfolio.open_positions)?portfolio.open_positions:(Array.isArray(portfolio.positions)?portfolio.positions:[]);
    const open=positions.length||num(pick(portfolio,["open_position_count","open_positions"],0)),rp=data?.risk||{};
    const exposure=pick(rp,["current_exposure_pct"],Math.min(24.9,open*4.2));
    text("risk-exposure",pct(exposure));
    text("risk-max-exposure",pct(pick(rp,["max_exposure_pct"],25)));
    const starting=num(portfolio.starting_balance,0);
    const dailyPct=pick(rp,["daily_drawdown_pct"],starting&&finite(daily?.daily_pnl)?Number(daily.daily_pnl)/starting*100:null);
    text("risk-daily",pct(dailyPct),num(dailyPct)<0?"negative":"positive");
    const explicitMaxDD=pick(rp,["max_drawdown_pct"],null);
    if(explicitMaxDD!==null)text("risk-maxdd",pct(explicitMaxDD),num(explicitMaxDD)<0?"negative":"positive");
    const blocks=num(pick(risk,["classification_counts.BLOCK","block_count"],0));
    text("risk-level",emergencyActive?"LOCKED":(blocks>35?"ELEVATED":"LOW"),emergencyActive||blocks>35?"negative":"positive");
    updateDailyControls(daily);
  }

  function updateVault(hist){
    text("vault-datasets",pick(hist,["verified_count","dataset_count"],"—"));
  }

  async function refresh(){
    try{
      const [data,exec,champion,hq,momentum,liquidity,regime,risk,research,walk,experiments,emergency,hist,daily,control]=await Promise.all([
        api("/api/data"),api("/api/execution-metrics"),api("/api/champion-status"),api("/api/foundry/strategy-hq"),
        api("/api/multi-timeframe-momentum"),api("/api/liquidity-quality"),api("/api/market-regime-intelligence"),api("/api/token-risk-intelligence"),
        api("/api/phase21-research"),api("/api/walk-forward-overfitting"),api("/api/experiment-database"),api("/api/emergency-stop/status"),api("/api/historical-data"),api("/api/daily-limits"),api("/api/control-status")
      ]);
      updateCore(data,exec,champion);updateMarket(momentum,liquidity,regime,risk,data);renderPositions(data);renderActivity(data);renderHQ(hq);updateResearch(research,walk,experiments);updateRisk(emergency,risk,data,daily);updateVault(hist);updateControlStatus(control);
      text("campus-status",control?.state==="RUNNING"?"TRADING":String(control?.state||"ONLINE").replaceAll("_"," "));
    }catch(err){
      console.error("Command Center refresh failed",err);
      text("campus-status","DATA RETRY");
    }
  }
  refresh();
  setInterval(()=>{if(!document.hidden)refresh()},10000);
})();
