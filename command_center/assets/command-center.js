(() => {
  "use strict";
  const W=1920,H=1080,stage=document.getElementById("stage");
  const views=[...document.querySelectorAll(".view")];
  let selectedCandidate=null, lastHQ=null, toastTimer=null;

  const $=id=>document.getElementById(id);
  const num=(v,d=0)=>Number.isFinite(Number(v))?Number(v):d;
  const money=(v)=>{
    const n=num(v,0);
    return `$${Math.abs(n).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}`;
  };
  const signedMoney=v=>{
    const n=num(v,0); return `${n>=0?"+":"-"}$${Math.abs(n).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}`;
  };
  const pct=(v,d=1)=>`${num(v,0).toFixed(d)}%`;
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
    const s=Math.min(window.innerWidth/W,window.innerHeight/H);
    stage.style.transform=`scale(${s})`;
    stage.style.left=`${Math.round((window.innerWidth-W*s)/2)}px`;
    stage.style.top=`${Math.round((window.innerHeight-H*s)/2)}px`;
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
  window.addEventListener("keydown",e=>{if(e.key==="Escape")openView("campus")});
  openView(location.hash.slice(1)||"campus",false);

  document.addEventListener("visibilitychange",()=>{
    document.body.classList.toggle("paused",document.hidden);
  });

  async function api(url){
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),5000);
    try{
      const r=await fetch(url,{cache:"no-store",signal:controller.signal});
      if(!r.ok)throw new Error(`${url}: ${r.status}`);
      return await r.json();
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
    text("selected-win",pct(c.win));text("selected-pf",c.pf.toFixed(2));
    text("selected-pnl",signedMoney(c.pnl),c.pnl>=0?"positive":"negative");
    text("selected-trades",c.trades);text("selected-fees",money(c.fees));text("selected-avg",signedMoney(c.avg));
    $("selected-spark").setAttribute("points",sparkPoints(c,index));
    const btn=$("promote-btn"),q=c.status==="QUALIFIED";
    btn.classList.toggle("disabled",!q);
    btn.dataset.qualified=q?"true":"false";
  }

  $("promote-btn").addEventListener("click",()=>{
    if(!selectedCandidate)return;
    if($("promote-btn").dataset.qualified!=="true"){
      showToast(`${selectedCandidate.id} is not QUALIFIED. Promotion remains locked.`);
      return;
    }
    showToast(`Promotion preview only: ${selectedCandidate.id} still requires production password + explicit confirmation. No strategy was changed.`,5000);
  });
  $("current-details").addEventListener("click",()=>showToast("Current strategy details are live-linked. No trading control was changed."));
  document.querySelectorAll(".selected-tabs button").forEach(b=>b.addEventListener("click",()=>{
    document.querySelectorAll(".selected-tabs button").forEach(x=>x.classList.toggle("active",x===b));
    if(b.textContent!=="Performance")showToast(`${b.textContent} panel is reserved for the production data adapter.`);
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
    const tradeCount=closed.length||num(pick(exec,["total_trades","successful_executions","total_executions"],0));
    const winDerived=decided.length?(winsList.length/decided.length)*100:0;
    const pfDerived=lossPnl?winsPnl/lossPnl:(winsPnl>0?Infinity:0);
    const win=num(pick(exec,["win_rate","win_rate_pct"],winDerived));
    const pfRaw=pick(exec,["profit_factor"],pfDerived);
    const pf=Number.isFinite(Number(pfRaw))?Number(pfRaw):0;
    const fees=num(pick(exec,["total_fees_usd","fees_paid_usd"],0));
    const todayTrades=num(pick(exec,["today_trades","today_trade_count"],tradeCount));
    const avg=tradeCount?realized/tradeCount:0;
    const base=starting||bal||1;
    const change=((bal-base)/base)*100;
    const bestDerived=closed.length?Math.max(...closed.map(t=>num(t.realized_pnl_usd??t.pnl_usd,0))):0;
    const worstDerived=closed.length?Math.min(...closed.map(t=>num(t.realized_pnl_usd??t.pnl_usd,0))):0;
    const derivedMaxDD=renderEquity(portfolio);

    text("campus-balance",money(bal));text("campus-balance-delta",`${change>=0?"+":""}${change.toFixed(1)}%`,change>=0?"positive":"negative");
    text("campus-pnl",signedMoney(realized),realized>=0?"positive":"negative");text("campus-unrealized",signedMoney(unrealized),unrealized>=0?"positive":"negative");
    text("campus-open",open);text("campus-trades",todayTrades);text("campus-win",pct(win));text("campus-pf",pf.toFixed(2));
    text("cmd-balance",money(bal));text("cmd-pnl",signedMoney(realized),realized>=0?"positive":"negative");text("cmd-unrealized",signedMoney(unrealized),unrealized>=0?"positive":"negative");
    text("cmd-win",pct(win));text("cmd-pf",pf.toFixed(2));text("cmd-open",open);text("cmd-trades",todayTrades);text("cmd-fees",money(fees));
    text("trade-open",open);text("trade-execs",tradeCount);text("trade-pnl",signedMoney(realized),realized>=0?"positive":"negative");text("trade-fees",money(fees));
    text("vault-pnl",signedMoney(realized),realized>=0?"positive":"negative");text("vault-win",pct(win));text("vault-pf",pf.toFixed(2));text("vault-fees",money(fees));text("vault-trades",tradeCount);text("vault-avg",signedMoney(avg),avg>=0?"positive":"negative");
    const best=num(pick(exec,["best_trade_usd","best_trade"],bestDerived)),worst=num(pick(exec,["worst_trade_usd","worst_trade"],worstDerived));
    text("vault-best",signedMoney(best),best>=0?"positive":"negative");text("vault-worst",signedMoney(worst),worst>=0?"positive":"negative");
    text("vault-wins",winsList.length||Math.round(tradeCount*(win/100)));text("vault-losses",lossesList.length||Math.max(0,tradeCount-Math.round(tradeCount*(win/100))));

    const champ=champion?.champion||{};
    const champName=pick(champ,["champion_version","strategy_id","name"],"NO CHAMPION");
    text("hq-current-name",champName);text("hq-current-ver",pick(champ,["version","strategy_version"],""));
    text("hq-current-win",pct(win));text("hq-current-pf",pf.toFixed(2));text("hq-current-pnl",signedMoney(realized),realized>=0?"positive":"negative");
    text("hq-current-trades",tradeCount);text("hq-current-avg",signedMoney(avg),avg>=0?"positive":"negative");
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
    const dailyPct=pick(rp,["daily_drawdown_pct"],starting?num(daily?.daily_pnl,0)/starting*100:0);
    text("risk-daily",pct(dailyPct),num(dailyPct)<0?"negative":"positive");
    const explicitMaxDD=pick(rp,["max_drawdown_pct"],null);
    if(explicitMaxDD!==null)text("risk-maxdd",pct(explicitMaxDD),num(explicitMaxDD)<0?"negative":"positive");
    const blocks=num(pick(risk,["classification_counts.BLOCK","block_count"],0));
    text("risk-level",emergencyActive?"LOCKED":(blocks>35?"ELEVATED":"LOW"),emergencyActive||blocks>35?"negative":"positive");
  }

  function updateVault(hist){
    text("vault-datasets",pick(hist,["verified_count","dataset_count"],"—"));
  }

  async function refresh(){
    try{
      const [data,exec,champion,hq,momentum,liquidity,regime,risk,research,walk,experiments,emergency,hist,daily]=await Promise.all([
        api("/api/data"),api("/api/execution-metrics"),api("/api/champion-status"),api("/api/foundry/strategy-hq"),
        api("/api/multi-timeframe-momentum"),api("/api/liquidity-quality"),api("/api/market-regime-intelligence"),api("/api/token-risk-intelligence"),
        api("/api/phase21-research"),api("/api/walk-forward-overfitting"),api("/api/experiment-database"),api("/api/emergency-stop/status"),api("/api/historical-data"),api("/api/daily-limits")
      ]);
      updateCore(data,exec,champion);updateMarket(momentum,liquidity,regime,risk,data);renderPositions(data);renderActivity(data);renderHQ(hq);updateResearch(research,walk,experiments);updateRisk(emergency,risk,data,daily);updateVault(hist);
      text("campus-status",data?.scanner?.status||"ONLINE");
    }catch(err){
      console.error("Command Center refresh failed",err);
      text("campus-status","DATA RETRY");
    }
  }
  refresh();
  setInterval(()=>{if(!document.hidden)refresh()},10000);
})();
