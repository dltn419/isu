
const $=s=>document.querySelector(s), money=n=>Math.round(n||0).toLocaleString('ko-KR')+'원', signed=n=>(n>0?'+':'')+(+n||0).toFixed(2)+'%', esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])), daytext=n=>`${n}일차 · ${Math.ceil(n/6)}분기`,
 risk={stable:'안정형',growth:'성장형',high:'고위험',medium:'중위험',low:'저위험'};
let newsScope='today',newsSector='전체';
let token=localStorage.getItem('haru_token')||'',S=null,tab='home',selected='HBEL',history=[],range='all',pickedDay=null,authMode='join',marketFilter='all',previewTab='home',previewPid=null,previewData=null,joinCode=new URLSearchParams(location.search).get('join')||'';
function toast(t){const el=$('#toast');el.textContent=t;el.style.display='block';clearTimeout(window._to);window._to=setTimeout(()=>el.style.display='none',4000)}
async function requestApi(url,opt={}){const rsp=await fetch('/api'+url,{method:opt.method||'GET',headers:{'Content-Type':'application/json',...(token?{'Authorization':'Bearer '+token}:{}),...(S?.room&&opt.method&&opt.method!=='GET'?{'X-Haru-Game-Generation':String(S.room.generation||0),'X-Haru-Expected-Day':String(S.room.day)}:{})},body:opt.body?JSON.stringify(opt.body):undefined});let data;try{data=await rsp.json()}catch{throw Error('서버 연결 오류')}if(!rsp.ok)throw Error(data.detail||'처리에 실패했습니다.');return data}
function setToken(d){token=d.token;localStorage.setItem('haru_token',token);tab='home';refresh().finally(()=>{if(!S)render()})}
let enteringRoom=false;
async function submitAuth(){
 if(enteringRoom)return;
 enteringRoom=true;
 const submit=$('.auth-form .submit');
 if(submit){submit.disabled=true;submit.textContent=authMode==='create'?'게임방을 만들고 있어요…':'접속하고 있어요…'}
 try{if(authMode==='create'){let d=await api('/rooms',{method:'POST',body:{mode:$('#leagueMode')?.value||'league',name:$('#roomName').value,password:$('#pw').value,start_cash:parseInt($('#startCash').value),design:selectedRoomDesign()}});clearRoomCreationDraft();setToken(d);toast('게임방 코드: '+d.code)}else if(authMode==='admin'){setToken(await api('/admin/login',{method:'POST',body:{code:$('#code').value,password:$('#pw').value}}))}else{setToken(await api('/join',{method:'POST',body:{code:$('#code').value,name:$('#nickname').value,pin:$('#pin').value}}))}}catch(e){toast(e.message);captureRoomCreationDraft();if(!S){const draft=['code','nickname','pw','pin'].map(k=>[k,$('#'+k)?.value]);render();for(const [k,v] of draft)if($('#'+k)&&v!=null)$('#'+k).value=v}}finally{enteringRoom=false}}
async function setDayReady(v){
 if(v&&!confirm('오늘의 투자 선택을 마쳤나요? 완료 후에는 다시 선택하기 전까지 거래할 수 없습니다.'))return;
 try{await api(v?'/day/complete':'/day/reopen',{method:'POST'});toast(v?'오늘 선택 완료! 교사에게 표시됩니다.':'선택 완료를 취소했습니다. 다시 거래할 수 있어요.');await refresh()}catch(e){toast(e.message)}
}
function logout(){leagueBroadcast=false;leagueDesk=null;clearGameDrafts();token='';S=null;localStorage.removeItem('haru_token');render()}
const assetsById=new WeakMap();
function asset(id){
 const assets=S.assets;
 let index=assetsById.get(assets);
 if(!index){index=new Map(assets.map(a=>[a.id,a]));assetsById.set(assets,index)}
 return index.get(id);
}
function metric(label,val,subtitle){return `<div class="card"><div class="muted small">${label}</div><div class="metric">${val}</div><div class="sub" style="margin-top:7px">${subtitle||''}</div></div>`}
async function detail(id,side='buy'){selected=id;currentSide=side;pickedDay=null;range='all';if(S?.role==='admin'&&tab==='preview')previewTab='detail';else tab='detail';companyTab='chart';closeModal();try{history=await api('/history/'+id)}catch(e){toast(e.message)}render();window.scrollTo(0,0)}
function svgchart(data,kind='price'){if(kind==='price')return candlechart(data);if(!data.length)return '<div class="empty">기록이 없습니다</div>';let W=680,H=225,l=36,r=14,t=24,b=30,vals=data.map(d=>kind==='net'?d.net:d.price),lo=Math.min(...vals),hi=Math.max(...vals);if(lo===hi){lo*=.9;hi*=1.1}let y=v=>t+(hi-v)/(hi-lo)*(H-t-b), x=i=>l+i*(W-l-r)/Math.max(1,data.length-1);let points=vals.map((v,i)=>`${x(i)},${y(v)}`).join(' ');let ix=Math.max(0,data.findIndex(d=>d.day===pickedDay));if(pickedDay==null||ix<0)ix=data.length-1;let picked=data[ix];return `<svg viewBox="0 0 ${W} ${H}" class="chart" role="img" aria-label="1일 단위 ${kind==='net'?'자산':'가격'} 차트"><line x1="${l}" x2="${W-r}" y1="${t}" y2="${t}" stroke="#e5ebf4"/><line x1="${l}" x2="${W-r}" y1="${(t+H-b)/2}" y2="${(t+H-b)/2}" stroke="#e5ebf4"/><line x1="${l}" x2="${W-r}" y1="${H-b}" y2="${H-b}" stroke="#e5ebf4"/><text x="0" y="${t+5}" font-size="11" fill="#718096">${Math.round(hi).toLocaleString()}</text><text x="0" y="${H-b}" font-size="11" fill="#718096">${Math.round(lo).toLocaleString()}</text><polyline class="chartline" points="${points}"/>${data.map((d,i)=>`<circle class="chartpoint" cx="${x(i)}" cy="${y(vals[i])}" r="${d.day===picked.day?5:3.2}" onclick="pickedDay=${d.day};render()"><title>${d.day}일차: ${money(vals[i])}</title></circle>`).join('')}<text x="${l}" y="${H-5}" fill="#718096" font-size="12">${data[0].day}일차</text><text x="${W-r}" y="${H-5}" fill="#718096" font-size="12" text-anchor="end">${data[data.length-1].day}일차</text></svg><div class="center sub">선택한 날짜: <b>${picked.day}일차</b> · ${money(kind==='net'?picked.net:picked.price)} ${kind==='price'?`(${signed(picked.change)})`:''} · 점을 눌러 날짜별로 확인</div>`}
function candlechart(data){
 if(!data.length)return '<div class="empty">아직 거래일 기록이 없어요.</div>';
 const W=680,H=260,l=55,r=15,t=21,b=36, lo0=Math.min(...data.map(d=>d.low??d.price)),hi0=Math.max(...data.map(d=>d.high??d.price));
 let gap=Math.max(1,(hi0-lo0)*.12),lo=Math.max(0,lo0-gap),hi=hi0+gap;
 const y=v=>t+(hi-v)/(hi-lo)*(H-t-b),step=(W-l-r)/data.length,x=i=>l+step*(i+.5),width=Math.min(22,Math.max(5,step*.52));
 let chosen=data.find(d=>d.day===pickedDay)||data[data.length-1];
 let candles=data.map((d,i)=>{let o=d.open??d.price,h=d.high??d.price,low=d.low??d.price,cl=d.close??d.price,color=cl>=o?'#db4764':'#2783d1',xx=x(i);
 return `<line x1="${xx}" y1="${y(h)}" x2="${xx}" y2="${y(low)}" stroke="${color}" stroke-width="2"/><rect x="${xx-width/2}" y="${Math.min(y(o),y(cl))}" width="${width}" height="${Math.max(2,Math.abs(y(o)-y(cl)))}" rx="1.5" fill="${color}"/><rect x="${xx-step/2}" y="${t}" width="${step}" height="${H-b-t}" fill="transparent" onclick="pickedDay=${d.day};render()" style="cursor:pointer"><title>${d.day}일차 시가 ${o} 고가 ${h} 저가 ${low} 종가 ${cl}</title></rect>${d.day===chosen.day?`<line x1="${xx}" x2="${xx}" y1="${t}" y2="${H-b}" stroke="#a5b4c8" stroke-dasharray="3 3"/>`:''}`}).join('');
 let lines=[hi0,(hi0+lo0)/2,lo0].map(v=>`<line x1="${l}" x2="${W-r}" y1="${y(v)}" y2="${y(v)}" stroke="#e6ebf2"/><text x="${l-5}" y="${y(v)+4}" text-anchor="end" fill="#728197" font-size="11">${Math.round(v).toLocaleString()}</text>`).join('');
 return `<svg viewBox="0 0 ${W} ${H}" class="chart" role="img" aria-label="게임 1일 단위 시가 고가 저가 종가 봉차트">${lines}${candles}<text x="${l}" y="${H-9}" font-size="12" fill="#718096">${data[0].day}일차</text><text x="${W-r}" y="${H-9}" text-anchor="end" font-size="12" fill="#718096">${data[data.length-1].day}일차</text></svg><div class="candle-key"><span><i class="candle-dot" style="background:#db4764"></i>상승 봉</span><span><i class="candle-dot" style="background:#2783d1"></i>하락 봉</span><span>봉을 누르면 날짜별 가격이 표시돼요</span></div><div class="news small" style="margin-top:8px"><b>${chosen.day}일차</b> · 시가 ${money(chosen.open)} · 고가 ${money(chosen.high)} · 저가 ${money(chosen.low)} · 종가 ${money(chosen.close)}</div><p class="hint">※ 하루 한 번 가격을 확정하는 게임이므로 봉의 고가·저가는 교육용 모의 값입니다.${data.some(d=>d.reconstructed)?' 기존 거래일의 봉은 종가 기록을 바탕으로 재구성했습니다.':''}</p>`
}
let currentSide='buy';function orderSide(side){currentSide=side;if($('#lg-qty'))$('#lg-qty').innerHTML=leagueQuickButtons();$('#buyBtn').classList.toggle('active',side==='buy');$('#sellBtn').classList.toggle('active',side==='sell');const submit=$('.trade-submit');if(submit)submit.textContent=(side==='buy'?'매수':'매도')+'하고 이유 저장';updateOrderTotal()}
function basePortfolio(){let p=S.player;let items=S.holdings.map(h=>({...h,a:asset(h.asset),val:h.qty*asset(h.asset).price}));let dep=S.deposits.filter(d=>d.status==='active').reduce((n,d)=>n+d.principal,0);let cashPct=p.net?100*p.cash/p.net:0;let vals=S.values||[];
return `<div class="cols3">${metric('내 총자산',money(p.net),'투자+현금+예금+받을 이자')}${metric('시작 이후 손익',money(p.profit),signed(p.profit/S.room.start_cash*100))}${metric('보유 현금',money(p.cash),`총자산의 ${cashPct.toFixed(1)}%`)}</div><div class="divider"></div><div class="grid"><div class="card"><h2>📈 내 자산 변화</h2>${svgchart(vals,'net')}<div class="line"></div><h3>내 자산 구성</h3><div class="percentbar"><span style="width:${Math.min(100,cashPct)}%"></span></div><p class="sub">현금 ${money(p.cash)} · 투자 ${money(items.reduce((n,h)=>n+h.val,0))} · 예금 ${money(dep)}${S.bond_income?.unpaid?' · 받을 채권 이자 '+money(S.bond_income.unpaid):''}</p></div><div class="card"><h2>보유 투자상품</h2><p class="sub">내가 가진 주식·ETF·채권·금에서 바로 매수하거나 매도할 수 있어요.</p>${items.length?items.map(h=>`<div class="rowitem"><div class="flex"><b>${esc(h.a.name)}</b><b>${money(h.val)}</b></div><div class="flex sub" style="margin-top:8px"><span>${h.qty}주 · 매입금액·수수료 ${money(h.cost)}</span><span class="${h.val-h.cost>=0?'up':'down'}">${signed(h.cost?(h.val-h.cost)/h.cost*100:0)}</span></div><div class="holding-prices"><div><span>평균매수가</span><b>${unitMoney(holdingAverage(h))}</b><small>매수 수수료 포함</small></div><div><span>현재가</span><b>${money(h.a.price)}</b><small>지금 매수·매도할 가격</small></div></div>${h.a.type==='bond'?bondTerms(h.a,h.qty):''}<div class="hold-actions"><button class="btn secondary sm" onclick="detail('${h.asset}','buy')">+ 추가 매수</button><button class="btn sm" onclick="detail('${h.asset}','sell')">− 매도</button></div></div>`).join(''):'<div class="empty">아직 주식·채권·금이 없어요. 시장에서 첫 거래를 해보세요.</div>'}<div class="line"></div><h3>예금 평가원금</h3><b>${money(dep)}</b></div></div>`}

async function setMarketMood(mood){try{await api('/admin/mood',{method:'POST',body:{mood}});toast('다음 거래일 뉴스 분위기를 설정했어요.');refresh()}catch(e){toast(e.message)}}
async function addNews(){try{await api('/admin/news',{method:'POST',body:{title:$('#nt').value,body:$('#nb').value,sector:$('#ns').value,impact:+$('#ni').value}});toast('뉴스를 발행했습니다.');refresh()}catch(e){toast(e.message)}}
async function changeCash(id,name){let a=prompt(name+' 학생의 현금 변동액을 입력하세요. (차감은 음수)', '10000');if(a===null)return;let b=prompt('변경 사유를 적으세요.','학습 활동 보상');if(!b)return;try{await api('/admin/cash',{method:'POST',body:{player_id:id,amount:parseInt(a),reason:b}});toast('현금을 변경했습니다.');refresh()}catch(e){toast(e.message)}}
async function loadShare(){
 const el=$('#shareBox');if(!el)return;
 try{
   const v=await api('/share');
   if(!el.isConnected)return;
   if(v.qr){el.innerHTML=`<b>📱 학생 참가 QR</b><p class="sub">QR을 태블릿으로 스캔하면 방 코드가 자동 입력됩니다. 학생은 이름과 개인 PIN만 입력하면 됩니다.</p><div style="text-align:center"><img alt="학생 참가 QR 코드" src="${v.qr}" style="width:min(240px,85%);image-rendering:pixelated;border-radius:12px;background:white;padding:8px" /></div><div style="word-break:break-all" class="small">${esc(v.url)}</div><button class="btn secondary sm jump" onclick="copyJoin()">학생 접속 주소 복사</button>`; window._shareUrl=v.url;}
   else el.innerHTML=`<b>📱 학생 참가 QR 준비 중</b><p class="sub">${esc(v.message||'외부 연결을 기다리는 중입니다.')} ${v.status==='starting'?'잠시 뒤 자동 갱신됩니다.':''}</p>`;
 }catch(e){el.innerHTML='<b>QR 연결 확인 실패</b><p class="sub">'+esc(e.message)+'</p>'}
}
function copyJoin(){navigator.clipboard.writeText(window._shareUrl||'').then(()=>toast('주소를 복사했습니다.')).catch(()=>prompt('주소를 복사하세요',window._shareUrl||''))}
