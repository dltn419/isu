/* 24일 · 교실 리그. Decisions and artwork only; all settlements are server-side. */
let leagueBroadcast=false, leagueDesk=null, leagueSound=false, leagueAudio=null;
const leagueMarks={
 HBEL:['#2855ba','M4 12h16M7 4v16M17 4v16'],NXDV:['#215f80','M4 19V5l16 14V5'],HBCP:['#7649c6','M6 6h12v12H6z M10 2v4m4-4v4M2 10h4m-4 4h4m4 4v4m4-4v4m4-12h4m-4 4h4'],SCNT:['#17689c','M12 2l8 4v6q-1 6-8 10-7-4-8-10V6z M9 11l2 2 4-4'],
 NURA:['#1c82be','M3 12l18-8-8 17-2-7z M11 14l9-9'],LTAI:['#7957ba','M4 19h16M4 15l16-9-9 10z'],NUTS:['#205d87','M4 18l8-13 8 13-8-4z'],ARLG:['#e16b32','M12 3L3 8v9l9 5 9-5V8zM3 8l9 5 9-5m-9 5v9'],
 DDFF:['#be5a30','M4 11h16q-1 9-8 9t-8-9M9 7V4m6 3V4'],GRTB:['#178360','M4 20l11-11M6 18Q2 5 20 4q0 17-14 14'],SWWV:['#b94d76','M3 8q4-6 9 0t9 0M3 16q4-6 9 0t9 0'],FMBR:['#928133','M12 21V9M12 13Q2 13 3 5q9 0 9 8M12 16q0-10 9-9 0 9-9 9'],
 MDON:['#018879','M5 12h14M12 5v14'],NFBI:['#5d579b','M3 12h5l3-7 4 14 2-7h4'],MDBW:['#037190','M8 3h8M10 3v6L4 20h16L14 9V3M8 14h8'],CLMD:['#2b81b5','M12 20C-8 6 9 0 12 8c3-8 20-2 0 12Z'],
 BRCL:['#4368b3','M7 18a5 5 0 010-10 6 6 0 0111 2 4 4 0 010 8Z'],MORB:['#b25a29','M4 8h16v11H4zM12 8V4M9 12v2m6-2v2'],PWGR:['#947122','M14 2L5 14h6l-1 8 9-13h-6z'],COED:['#3288b9','M12 2v20M3 7l18 10M3 17L21 7']
};
function leagueMark(k){
 const [color,d]=leagueMarks[k];
 return `<span class="company-avatar league-mark" style="--brand-ink:${color}"><svg aria-hidden="true" width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg></span>`;
}
function leagueTone(type){
 if(!leagueSound)return;
 try{
  const ctx=leagueAudio??=new (window.AudioContext||window.webkitAudioContext)();ctx.resume();
  const osc=ctx.createOscillator(),vol=ctx.createGain(),t=ctx.currentTime;
  osc.type='sine';osc.frequency.setValueAtTime(type==='news'?300:540,t);
  osc.frequency.exponentialRampToValueAtTime(type==='news'?810:365,t+.125);
  vol.gain.setValueAtTime(.04,t);vol.gain.exponentialRampToValueAtTime(.0001,t+.18);
  osc.connect(vol);vol.connect(ctx.destination);osc.start(t);osc.stop(t+.19);
 }catch{leagueSound=false}
}
function leagueSoundButton(){
 return `<button class="lg-option" aria-pressed="${leagueSound}" onclick="leagueSound=!leagueSound;leagueTone('trade');render()">효과음 ${leagueSound?'켜짐':'꺼짐'}</button>`;
}
const ldelta=x=>(x>0?'+':'')+money(x);
const ldiff=x=>x===0?'같아요':billions(Math.abs(x))+(x>0?' 더 많아요':' 더 적어요');
function leagueBars(rows){
 const maximum=Math.max(...rows.map(x=>x[1]),1);
 return `<div class="lg-bars">${rows.map(([label,v],i)=>`<div><span>${label}</span><i><em style="width:${100*v/maximum}%"></em></i><strong>${billions(v)}</strong></div>`).join('')}</div>`;
}
function leagueReport(r,compact=false){
 if(!r)return '';
 const prior=r.quarter?latestReport(r.asset,r.quarter-1):null;
 const f=latestEstimate(r.asset,r.quarter+1);
 const rows=prior?[['지난번',prior.profit],['발표 직전 예상',r.market_expected_profit],['실제로 남은 돈',r.profit]]:[['지난번',r.profit],...(f?[['시장 예상',f.profit]]:[])];
 return `<div class="lg-report">
 <div class="lg-overline">${r.quarter?r.quarter+'분기':'시작 전'} 회사 성적표 · 가상 억 원</div>
 <div class="lg-math"><div>팔아서 번 돈<b>${billions(r.revenue)}</b><small>매출</small></div><b>−</b><div>쓴 돈<b>${billions(r.revenue-r.profit)}</b><small>비용</small></div><b>=</b><div>남은 돈<b>${billions(r.profit)}</b><small>영업이익</small></div></div>
 ${leagueBars(rows)}
 <p>${prior?`지난번보다 ${ldiff(r.profit-prior.profit)}. 시장 예상보다 ${ldiff(r.profit-r.market_expected_profit)}.`:'시장 예상은 발표 전에 사람들이 기대한 금액이에요.'}</p>
 <div class="lg-plain">100원어치 팔면 <b>${r.margin.toFixed(1)}원</b> 남았어요. <small>영업이익률</small></div>
 ${compact?'':`<details><summary>가지고 있는 돈과 갚을 돈</summary><p>현금 ${billions(r.cash)} · 빚 ${billions(r.debt)}. 빚은 앞으로 갚아야 하는 돈이에요. 갚는 날짜와 앞으로 벌 돈도 살펴야 해요.</p></details>`}
 </div>`;
}
function leagueCompare(initial,second='',third='',q=latestReport(initial)?.quarter||0){
 const stocks=S.assets.filter(a=>a.type==='stock'), ids=[initial,second||stocks.find(a=>a.id!==initial&&a.sector===asset(initial).sector)?.id,third].filter(Boolean);
 const slot=(id,i)=>`<div class="lg-column"><select aria-label="${i+1}번째 기업" onchange="leagueChangeCompare(${q})">${stocks.map(a=>`<option value="${a.id}" ${a.id===id?'selected':''}>${esc(a.name)}</option>`).join('')}</select>
 ${leagueReport(latestReport(id,q))}
 <button class="btn secondary sm" onclick="detail('${id}')">가격과 뉴스 보기</button></div>`;
 showModal(`<div class="modal-titlebar"><h2>${q?q+'분기':'기준 실적'} · 회사 비교</h2><button class="modal-x" onclick="closeModal()" aria-label="닫기">×</button></div>
 <p>회사 크기가 다를 땐 <b>100원어치 팔고 남긴 돈</b>을 비교해 봐요. 막대 길이는 회사 안에서만 비교해요.</p>
 <div class="lg-compare">${ids.map(slot).join('')}</div>
 <button class="text-btn" onclick="leagueChangeCompare(${q},true)">${ids.length===2?'＋ 회사 하나 더':'두 회사만 비교'}</button>`,'회사 실적 비교');
}
function leagueChangeCompare(q,toggle=false){
 const ids=[...document.querySelectorAll('.lg-column select')].map(el=>el.value);
 if(new Set(ids).size<ids.length){toast('서로 다른 회사를 골라 주세요.');return}
 if(toggle){if(ids.length>2)ids.pop();else ids.push(S.assets.find(a=>a.type==='stock'&&!ids.includes(a.id)).id)}
 leagueCompare(ids[0],ids[1],ids[2]||'',q)
}
function leagueStory(){
 const s=S.league.story,a=asset(s.focus),done=S.room.day===s.target;
 return `<section class="lg-cover ${done?'lg-reveal':''}"><div class="lg-copy"><div class="lg-overline">${s.q}분기 · ${esc(s.title)}　/　${done?'발표 완료':S.room.day===23?'마지막 주문 · 내일 자동 정산':s.target+'일차 발표'}</div>
 <h2>${esc(s.lead)}</h2><strong>${esc(a.name)} · ${esc(s.topic)}</strong>
 <p>${esc(s.hint)}</p>
 <div class="lg-progress" aria-label="이번 분기 ${(S.room.day-1)%6+1}일째">${Array.from({length:6},(_,i)=>`<i class="${i<=(S.room.day-1)%6?'on':''}"></i>`).join('')}</div>
 </div></section>`
}
function leagueFacts(k){
 const s=S.league.story,c=s.cases?.[k],h=S.league.clues.find(x=>x.asset===k),a=asset(k);
 if(c&&S.room.day===s.target-1)return `<h3>${esc(a.name)} · 남길 돈은 얼마일까?</h3>${leagueBars([['실패하면',c.miss],['시장 예상',c.expected],['성공하면',c.win]])}
 <p>네 경우 중 ${c.chances}가지에서 성공해요. ${s.q===2?'특송에 드는 비용도 뺐어요.':s.q===3?'가격을 낮춘 쪽은 주문을 따도 한 건당 덜 남아요.':''}</p>`;
 if(h)return `<h3>${esc(h.title)}</h3><small>주문 수 ${pct(h.order_pct)}　·　한 개 가격 ${pct(h.price_pct)}</small><p>팔아서 번 돈 ${billions(h.revenue)} − 쓴 돈 ${billions(h.cost)} = <b>남은 돈 ${billions(h.profit)}</b></p>
 ${leagueBars([['지난번',h.previous],['시장 예상',h.expected],['현장 예상',h.profit]])}
 <p>시장이 기대한 것보다 <b>${ldiff(h.profit-h.expected)}</b>. ${esc(h.reason)}</p>
 <div class="lg-plain">이 전망에 가까워질 가능성 <b>${h.odds}%</b> · 내일 확인</div>`;
 return leagueReport(latestReport(k),true)
}
function leagueChoices(k,full=false){
 const s=S.league.story,h=S.league.clues.find(x=>x.asset===k);
 const options=h?['주문이 늘 것 같아','비용을 살펴봤어','시장 예상과 비교했어','전망이 불확실해']:s.cases?.[k]?['성공할 가능성','기대에 못 미칠까 봐',s.q===1?'취소가 걱정돼':s.q===3?'가격을 지켰어':'시간이 부족해','위험을 줄이려고']:['예상보다 더 남길 것 같아','가격이 많이 변했어','여러 곳에 나누려고','현금을 남기려고'];
 return `<div class="lg-chips">${options.map(x=>`<button type="button" onclick="leagueReason(this,${full})">${x}</button>`).join('')}</div>`
}
function leagueReason(el,full){
 const group=el.parentElement;
 group.querySelectorAll('button').forEach(b=>b.classList.toggle('picked',b===el));
 if(full){$('#reason').value=el.textContent;captureTradeDraft()}
 else {leagueDesk.reason=el.textContent}
}
function leagueQuickButtons(){
 const buying=currentSide==='buy';
 return `<div class="lg-quick">${(buying?[10,25,50,100]:[25,50,100]).map(v=>`<button type="button" onclick="leagueFill(${v})">${v===100?(buying?'최대':'전부'):v+'%'}</button>`).join('')}</div>`
}
function leagueFill(percent){
 const a=asset(selected),q=tradeOrderQuote();
 setTradeEntryMode('quantity');
 $('#qty').value=currentSide==='buy'?quantityForAmount({amount:Math.floor(q.cash*percent/100),price:a.price,side:'buy',cash:q.cash}):Math.min(q.held,Math.ceil(q.held*percent/100));
 updateOrderTotal();captureTradeDraft();
}
async function leagueTrade(k,id){
 const fresh=tradeDrafts[k]||{};
 tradeDrafts[k]={...fresh,ids:[...new Set([id,...(fresh.ids||[])])].filter(Boolean).slice(0,5)};
 await detail(k);
 document.querySelector('.trade-panel')?.scrollIntoView({block:'start',behavior:'smooth'});
}

function leagueDeskView(){
 const l=S.league,s=l.story,d=S.room.day;
 if(!leagueDesk||leagueDesk.day!==d||leagueDesk.code!==S.room.code||leagueDesk.gen!==S.room.generation||leagueDesk.pid!==S.player.id){
  leagueDesk={day:d,code:S.room.code,gen:S.room.generation,pid:S.player.id,k:d%6===5||d%6===0?s.focus:l.clues[0]?.asset||s.focus,delta:0,reason:'',extra:''};
 }
 const k=leagueDesk.k,a=asset(k),h=l.clues.find(h=>h.asset===k),id=h?.id||s.id;
 const held=S.holdings.find(x=>x.asset===k)?.qty||0;
 const options=[...new Set([...l.clues.map(v=>v.asset),s.focus,s.rival].filter(Boolean))];
 const switching=options.map(key=>{
  const company=asset(key),clue=l.clues.find(v=>v.asset===key);
  return `<button class="lg-company ${key===k?'picked':''}" aria-pressed="${key===k}" onclick="leagueChoose('${key}')">${companyAvatar(company)}<span>${esc(company.name)}<small>${clue?'판매액 '+pct(clue.revenue_pct):'분기 사건'}</small></span></button>`;
 }).join('');
 return `<div class="lg-sectionhead"><h2>${d%6===5?'내일 발표를 앞둔 선택':d%6===0?'발표 결과 살펴보기':'내일 확인할 현장 소식'}</h2><button class="text-btn" onclick="go('news')">뉴스 전체 보기 ›</button></div>
 ${options.length>1?`<div class="lg-firms">${switching}</div>`:''}
 <section class="lg-desk">
 <article class="lg-sheet">
 <div class="lg-companytitle">${companyAvatar(a)}<div><h2>${esc(a.name)}</h2><small>${a.sector} · ${risk[a.risk]}</small></div><div class="lg-right"><b>${money(a.price)}</b><small class="${a.change>=0?'up':'down'}">오늘 ${pct(a.change)}</small></div></div>
 ${leagueFacts(k)}
 <div class="lg-links"><button onclick="openArticle(${id})">기사 원문</button><button onclick="detail('${k}')">차트 · 상세 주문</button><button onclick="leagueCompare('${k}','${s.rival&&k===s.focus?s.rival:''}')">회사 비교</button></div>
 </article>
 <article class="lg-sheet lg-order">
 <div class="lg-sectionhead"><h3>내 선택</h3><b>보유 ${held}주</b></div>
 ${S.room.phase!=='trading'?'<p>거래가 끝났어요. 다음 발표를 기다려요.</p>':`
 <div class="lg-controls"><button onclick="leagueAdjust(-1)" aria-label="한 주 줄이기">−</button><strong id="lg-size">유지</strong><button onclick="leagueAdjust(1)" aria-label="한 주 늘리기">＋</button></div>
 <div class="lg-quick"><button onclick="leagueSet(${-held})" ${!held?'disabled':''}>전부 팔기</button><button onclick="leagueSet(0)">유지</button><button onclick="leagueBudget(25)">현금 25%</button><button onclick="leagueBudget(50)">50%</button><button onclick="leagueBudget(100)">최대</button></div>
 <div id="lg-after" aria-live="polite"></div>
 <div class="lg-overline">이유 고르기 · 직접 적어도 돼요</div>${leagueChoices(k)}
 <input class="input" id="lg-extra" maxlength="200" placeholder="내 생각 더하기 (선택)" value="${esc(leagueDesk.extra)}" oninput="leagueDesk.extra=this.value">
 <button class="btn dark" id="lg-submit" onclick="leagueSubmit()" ${S.demo||S.role!=='player'?'disabled':''}>결정하기</button>`}
 </article></section>`
}
function leagueChoose(k){Object.assign(leagueDesk,{k,delta:0,reason:'',extra:''});render()}
function leagueSet(n){leagueDesk.delta=n;leagueUpdate()}
function leagueAdjust(v){leagueSet(leagueDesk.delta+v)}
function leagueBudget(p){
 const a=asset(leagueDesk.k),cash=S.player.cash;
 leagueSet(quantityForAmount({amount:Math.floor(cash*p/100),price:a.price,side:'buy',cash}))
}
function leagueUpdate(){
 if(!$('#lg-after')||!leagueDesk||!S.league)return;
 const data=myData(),{k,reason}=leagueDesk,a=asset(k),c=S.room.day%6===5&&S.league.story.cases?.[k];
 const cash=data.player.cash,held=data.holdings.find(x=>x.asset===k)?.qty||0;
 const n=leagueDesk.delta=Math.max(-held,Math.min(leagueDesk.delta,quantityForAmount({amount:cash,price:a.price,side:'buy',cash})));
 const fee=n?quoteFee(Math.abs(n)*a.price):0,after=held+n;
 const label=n?number(Math.abs(n))+'주 '+(n>0?'매수':'매도'):held?'그대로 유지':'기다릴래';
 const estimate=p=>(Math.round(a.price*(1+p/100))-a.price)*after-fee;
 $('#lg-size').textContent=label;
 $('.lg-order').inert=tradeSubmitting;
 $('#lg-submit').disabled=tradeSubmitting||S.demo||S.role!=='player';
 $('#lg-submit').textContent=tradeSubmitting?'주문 처리 중…':n?label+' 확인하기':isSolo()?(S.room.day===23?'주문 없이 결산하기':held?'그대로 유지하고 다음 날':'오늘은 쉬고 다음 날'):data.player.day_ready?'다시 선택하기':label+' · 오늘 완료';
 document.querySelectorAll('.lg-order .lg-chips button').forEach(b=>b.classList.toggle('picked',b.textContent===reason));
 $('#lg-after').innerHTML=`<div class="lg-line"><span>남길 주식 <b>${number(after)}주</b></span><span>남는 현금 <b>${money(cash-n*a.price-fee)}</b></span></div>
 <div class="lg-outcome"><b>${c?'실패 / 성공':'주가 −5% / ＋5% 가정'}</b><strong>${ldelta(estimate(c?c.down:-5))} / ${ldelta(estimate(c?c.up:5))}</strong></div>
 <small>주문 수수료 ${money(fee)} 포함. ${c?'발표 효과만 계산했어요. 시장 흐름도 영향을 줘요.':'내일의 손익 예시예요. 실제로 더 오르거나 내릴 수 있어요.'}</small>`;
}
async function leagueSubmit(){
 if(tradeSubmitting||S.demo||S.role!=='player')return;
 const {delta:n,k,reason,extra,day}=leagueDesk;
 if(!n)return setReady(!S.player.day_ready);
 const a=asset(k),why=[reason,extra.trim()].filter(Boolean).join(' · ');
 if(why.length<2)return toast('내 생각과 가까운 이유를 하나 골라 주세요.');
 const fee=quoteFee(Math.abs(n)*a.price),id=S.league.clues.find(x=>x.asset===k)?.id||S.league.story.id;
 if(!confirm(`${a.name} ${Math.abs(n)}주 ${n>0?'매수':'매도'}\\n수수료 ${money(fee)} 포함 · ${n>0?'결제':'수령'} ${money(Math.abs(n*a.price+fee))}\\n${why}\\n이대로 주문할까요?`.replaceAll('\\n','\n')))return;
 tradeSubmitting=true;leagueUpdate();
 try{
  const receipt=await sendOrder({asset:k,qty:Math.abs(n),side:n>0?'buy':'sell',reason:why,evidence_ids:[id],expected_day:day,expected_price:a.price});
  if(!receipt||!leagueDesk||leagueDesk.day!==day)return;
  Object.assign(leagueDesk,{delta:0,reason:'',extra:''});leagueTone('trade');
  render();toast(isSolo()?'거래와 근거를 저장했어요. 다른 회사도 살펴보거나 다음 날로 넘어가세요.':'거래와 근거를 저장했어요. 선택을 모두 마치면 오늘 완료를 눌러요.');
 }catch(e){toast(e.message);await refresh()}finally{tradeSubmitting=false;leagueUpdate()}
}
function leagueVotes(){
 const {votes:v,closed:d,vote_asset:k}=S.league;
 if(!v)return '';
 return `<div class="lg-votes"><b>${d}일차 · ${esc(asset(k)?.name)} 마감</b>${[['늘림',v.buy],['유지',v.hold],['줄임',v.sell],['관망',v.wait],['미응답',v.absent]].map(([title,count])=>`<span>${title} <b>${count}명</b></span>`).join('')}</div>`
}
async function leagueRival(rival){
 try{await api('/rival',{method:'POST',body:{rival,quarter:S.league.story.q}});await refresh();toast('이번 분기 맞수를 골랐어요.')}catch(e){toast(e.message)}
}
function leagueBots(allow=true){
 const l=S.league,s=l.story,canPick=allow&&S.role==='player'&&!S.demo&&S.room.phase==='trading'&&S.room.day<s.target;
 return `<div class="lg-sectionhead"><h2>${s.q}분기 맞수</h2><small>${l.closed?l.closed+'일차 마감까지의 선택':'첫 마감 뒤 선택 공개'} · 현재 시세 기준</small></div>
 <div class="lg-bots">${[...l.bots].sort((a,b)=>b.net-a.net).map(b=>{
  const picks=b.trades.map(([k,n])=>asset(k).name+' '+(n>0?'+':'')+n+(k==='GOLD'?'g':'주')).join(' · ');
  return `<article class="lg-bot ${l.rival===b.id?'picked':''}"><div class="lg-line"><h3><span class="lg-botid ${b.id}">${b.name.slice(0,1)}</span> ${b.name}</h3><strong>${pct((b.net/S.room.start_cash-1)*100)}</strong></div>
  <div class="lg-plain">${b.style} · 누적 ${money(b.net)}</div>
  <p>${esc(picks||(!b.day?'아직 공개된 주문이 없어요.':'거래 없이 유지'))}</p><small>${esc(b.reason)}</small>
  ${canPick?`<button class="lg-option" onclick="leagueRival('${b.id}')" aria-pressed="${l.rival===b.id}">${l.rival===b.id?'✓ 내 맞수':'맞수로 선택'}</button>`:''}</article>`
 }).join('')}</div>`
}
function leagueReview(personal=true){
 const l=S.league;
 if(!l.chapters.length)return '';
 return `<div class="lg-rounds">${l.chapters.slice().reverse().map((ch,i)=>{
  const s=ch.story,bot=l.bots.find(b=>b.id===ch.rival),r=ch.rates[ch.rival];
  return `<details ${i===0?'open':''}><summary>${s.q}분기 · ${esc(s.lead)} ${ch.rank&&personal?'　'+ch.rank+'위 / '+ch.total+'명':''}</summary>
  <div class="lg-roundbody">${personal&&ch.gain!=null?`<p>이번 분기 <b>${pct(ch.gain)}</b> ${bot?' · '+bot.name+' '+pct(r)+'　'+(ch.gain>r?'승리':ch.gain<r?'패배':'무승부'):''} ${ch.before?' · 우리 반 누적 '+ch.before+'위 → '+ch.after+'위':''}</p>`:''}
  ${ch.effects.map(e=>`<div class="lg-plain"><b>${esc(asset(e.asset).name)} · 한 주당 ${ldelta(e.change)}</b>
  ${personal?`<p>발표 전 ${e.delta?Math.abs(e.delta)+'주 '+(e.delta>0?'매수':'매도'):'그대로 유지'} · ${e.qty}주 보유. ${e.reason?'“'+esc(e.reason)+'”':''}</p>
  <b>그대로 뒀을 때와 차이 ${ldelta(e.difference)}</b> <small>발표 전 주문 수수료 포함 · 발표 시세 기준</small>`:''}
  <p>${l.bots.map(b=>b.name+' '+(e.bots[b.id]?((e.bots[b.id]>0?'+':'')+e.bots[b.id]+'주'):'유지')).join('　')}</p></div>`).join('')}
  <small>${esc(s.question)}</small> ${personal?`<button class="text-btn" onclick="openArticle(${s.id})">당시 발표 다시 보기</button>`:''}
  </div></details>`
 }).join('')}</div>`
}

function leagueHome(){
 const p=S.player,finished=S.room.phase==='finished';
 if(isSolo()&&finished)return `<div class="lg-wrap">${soloResult()}${leagueStory()}${leagueReview()}${leagueBots(false)}</div>`;
 return `<div class="lg-wrap">
 <div class="lg-wealth"><b>${S.room.day}일차</b><span>총자산 <b>${money(p.net)}</b></span><span>주문 가능 <b>${money(p.cash)}</b></span><span>수익 <b>${Math.abs(p.profit/S.room.start_cash)<.0005?ldelta(p.profit):pct(p.profit/S.room.start_cash*100)}</b></span>
 <button class="lg-option" onclick="go('earnings')">분기 실적</button>${leagueSoundButton()}${isSolo()?soloButton():!S.demo&&S.role==='player'&&S.room.phase==='trading'?`<button class="btn dark sm" onclick="setReady(${!p.day_ready})">${p.day_ready?'✓ 완료 · 다시 선택':'오늘 선택 완료'}</button>`:''}</div>
 ${isSolo()?soloScores():''}
 ${leagueStory()}
 ${S.room.day%6===0?leagueReview():''}
 ${finished?'':leagueDeskView()}${leagueVotes()}
 ${leagueBots()}
 ${S.room.day%6?leagueReview():''}
 ${finished?'':`<div class="lg-sectionhead"><h2>다른 관점으로 보기</h2>${smallLink('분기 실적',"go('earnings')")}</div>${npcPanel(true)}`}
 </div>${finished?finaleView():''}`
}
function leagueProject(enabled){
 leagueBroadcast=enabled;closeModal();
 if(enabled){document.documentElement.requestFullscreen?.().catch(()=>{})}
 else if(document.fullscreenElement)document.exitFullscreen().catch(()=>{});
 render();window.scrollTo(0,0);
}
function leagueTeacher(){
 const s=S.league.story;
 return `<div class="lg-wrap"><div class="lg-wealth"><b>${S.room.mode==='open'?'자유 시장 · 2배 허용':'교실 리그'} · ${s.q}분기</b>
 <span>${S.room.day===23?'오늘 마지막 주문 · 다음 날 자동 정산':'마지막 주문 23일차 · 결산 24일차'}</span>
 <button class="btn dark sm" onclick="leagueProject(true)">교실 중계 열기</button></div>
 ${leagueStory()}${leagueVotes()}${S.room.day%6===0?leagueReview(false):''}</div>`
}
function leagueScreen(){
 const l=S.league,s=l.story,r=S.room,end=r.phase==='finished',d=r.day;
 const cards=d%6===5?Object.keys(s.cases):d%6===0?[]:l.clues.map(h=>h.asset);
 return `<main class="lg-screen"><div class="lg-wrap">
 <header class="lg-wealth">${brand()}<b>${d}일차 / 24일</b><span>${end?'결산 완료':r.phase==='closed'?'토론 중':S.ready_count+' / '+S.players_count+'명 완료'}</span><div id="classroom-clock">${classClock()}</div>${leagueSoundButton()}
 ${end?'':`<button class="btn dark" data-admin-action onclick="adminAction('advance')">${d===23?'최종 발표와 정산':d%6===5?'결과 발표':'다음 날 열기'}</button>
 ${r.phase==='trading'?`<button class="lg-option" data-admin-action onclick="adminAction('close')">토론을 위해 마감</button>`:''}`}
 <button class="text-btn" onclick="leagueProject(false)">중계 종료</button></header>
 ${leagueStory()}${leagueVotes()}
 <div class="lg-sectionhead"><h2>${esc(s.question)}</h2><span>${r.phase==='trading'?'거래 중 · 이번 선택은 마감 뒤 공개':'교실 중계'}</span></div>
 ${d%6===0?leagueReview(false):d%6===5?`<div class="lg-bots">${cards.map(k=>`<div class="lg-sheet">${leagueFacts(k)}</div>`).join('')}</div>`:`<div class="lg-board">${cards.map(k=>{const h=l.clues.find(v=>v.asset===k);return `<div>${companyAvatar(asset(k))}<b>${esc(asset(k).name)}</b><span>시장 예상 ${billions(h.expected)}</span><strong>현장 예상 ${billions(h.profit)}</strong><small>전망 가능성 ${h.odds}%</small></div>`}).join('')}</div>`}
 ${leagueBots(false)}</div></main>`
}
function leagueEarnings(a,r){
 const q=r.quarter,ids=(S.reports||[]).filter(x=>x.quarter===q);
 return `<section class="lg-sheet"><div class="lg-sectionhead"><div class="lg-companytitle">${companyAvatar(a)}<h2>${esc(a.name)}</h2></div><button class="btn secondary sm" onclick="leagueCompare('${a.id}','','',${q})">회사 비교</button></div>
 ${leagueReport(r)}
 <div class="lg-links"><button onclick="detail('${a.id}')">가격과 주문</button>${r.evidence_ids.length?`<button onclick="openArticle(${r.evidence_ids[0]})">관련 기사</button>`:''}</div>
 <details class="disclosure"><summary>자세한 숫자와 변화율</summary>${financialTiles(r)}${q?expectationsChart(r):''}${reportTrend(a.id)}</details></section>
 <section class="lg-sheet"><h3>100원어치 팔면 얼마가 남을까?</h3>
 <div class="lg-firms">${ids.filter(x=>asset(x.asset)?.sector===a.sector).map(x=>`<button class="lg-company ${x.asset===a.id?'picked':''}" onclick="earningsAsset='${x.asset}';render()">${companyAvatar(asset(x.asset))}<span>${esc(asset(x.asset).name)}<small>${x.margin.toFixed(1)}원</small></span></button>`).join('')}</div></section>`
}
