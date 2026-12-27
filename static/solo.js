/* The save slot is separate from classroom sign-in. Only an opaque player
   credential and the resume label are kept here. All trades settle on-server. */
const SOLO_KEY='haru_solo_v1';
let soloBusy=false,soloWriting=false;
async function saveSoloChoice(url,opt){
 if(soloWriting||soloBusy||tradeSubmitting)throw Error('앞선 선택을 저장하고 있어요.');
 soloWriting=true;
 try{return await requestApi(url,opt)}
 finally{soloWriting=false}
}
function confirmSoloDrafts(){
 captureTradeDraft();
 const order=leagueDesk?.delta||Object.values(tradeDrafts).some(t=>t.reason?.trim()||t.amount||Number(t.qty)>1);
 const note=$('#note-thesis')?.value.trim()||$('#note-risk')?.value.trim()||noteDraft.thesis?.trim()||noteDraft.risk?.trim();
 if(!order&&!note)return true;
 return confirm((order&&note?'작성 중인 주문과 메모는':order?'아직 제출하지 않은 주문은':'작성 중인 메모는')+' 저장되지 않아요. 계속할까요?');
}
function isSolo(){return S?.room?.mode==='solo'}
function soloSave(){
 try{
  const data=JSON.parse(localStorage.getItem(SOLO_KEY));
  return data?.token&&typeof data.token==='string'&&Number.isInteger(data.day)?data:null;
 }catch{return null}
}
function rememberSolo(newGame=false){
 if(!isSolo())return;
 const {day,phase}=S.room;
 const current=soloSave();
 if(!newGame&&current&&(current.token!==token||current.day>day))return;
 try{
  localStorage.setItem(SOLO_KEY,JSON.stringify({token,day,finished:phase==='finished'}));
 }catch{toast('저장 공간이 부족해요. 이 창을 닫으면 다시 이어서 할 수 없어요.')}
}
function soloEntry(){
 const save=soloSave();
 const title=save?(save.finished?'혼자하기 · 결산 보기':'혼자하기 · 이어하기'):'혼자하기';
 const desc=save?(save.finished?'24일차 최종 순위와 투자 기록':save.day+'일차부터 계속하기'):'10만 원으로 AI 3명과 24일 대결';
 return `<div class="solo-entry">
 <button id="solo-play" type="button" onclick="startSolo()" class="solo-start">
 <span class="solo-icon" aria-hidden="true"><svg width="32" height="32" viewBox="0 0 32 32" fill="none"><path d="M9 9h14c5 0 6 10 6 15 0 3-3 4-5 2l-4-4h-8l-4 4c-2 2-5 1-5-2 0-5 1-15 6-15Z" fill="currentColor"/><path d="M8 16h6m-3-3v6" stroke="#143d42" stroke-width="2" stroke-linecap="round"/><circle cx="20" cy="17" r="1.65" fill="#143d42"/><circle cx="24" cy="14" r="1.65" fill="#143d42"/></svg></span>
 <span><b>${title}</b><small>${desc}</small></span>${icon('arrow')}</button>
 ${save?'<button class="solo-again" type="button" onclick="startSolo(true)">새 게임</button>':''}</div>`;
}
function soloUrl(on){
 const u=new URL(location.href);
 if(on){u.searchParams.set('solo','1');u.searchParams.delete('join')}
 else u.searchParams.delete('solo');
 window.history.replaceState(null,'',u.pathname+u.search+u.hash);
}
function soloLoading(message){
 const layer=document.createElement('div');
 layer.className='solo-loading';layer.setAttribute('role','status');
 layer.innerHTML=`<div><i></i><b>${esc(message)}</b></div>`;
 document.body.append(layer);
 $('#app').inert=true;
 return ()=>{layer.remove();$('#app').inert=false};
}
async function startSolo(fresh=false){
 if(enteringRoom||soloBusy||tradeSubmitting||savingChoice)return;
 const saved=soloSave(),resume=!fresh&&saved;
 if(fresh&&saved&&!saved.finished&&!confirm(saved.day+'일차 진행 기록을 새 게임으로 바꿀까요?'))return;
 if(fresh&&saved?.finished&&!confirm('지난 결산을 닫고 새로운 시장에서 시작할까요?'))return;
 soloBusy=true;
 const finish=soloLoading(resume?'저장한 시장을 여는 중…':'AI 세 명이 시장에 입장하고 있어요…');
 try{
  const res=await fetch(resume?'/api/state':'/api/solo',{method:resume?'GET':'POST',cache:'no-store',
   headers:resume?{Authorization:'Bearer '+saved.token}:{}});
  if(!res.ok){
   if(resume&&[401,404].includes(res.status)){
    if(soloSave()?.token===saved.token)localStorage.removeItem(SOLO_KEY);
    throw Error('저장한 게임을 찾지 못했어요. 새 게임을 시작해 주세요.');
   }
   throw Error('시장에 연결하지 못했어요. 잠시 후 다시 시도해 주세요.');
  }
  const data=await res.json(),game=resume?data:data.state,playerToken=resume?saved.token:data.token;
  if(game?.room?.mode!=='solo'||game.role!=='player'||!playerToken)throw Error('혼자하기 정보를 확인하지 못했어요.');
  ++tradeRevision;captureRoomCreationDraft();clearGameDrafts();closeDayTransition();
  leagueBroadcast=false;leagueDesk=null;token=playerToken;S=game;
  soloUrl(true);rememberSolo(!resume);syncClassClock(S.progression);render();window.scrollTo(0,0);
 }catch(e){
  if(!S){token='';soloUrl(false);render()}
  toast(e instanceof TypeError?'연결이 끊겼어요. 다시 시도해 주세요.':e.message);
 }finally{soloBusy=false;finish()}
}
function leaveSolo(expired=false){
 if(!expired){
  if(soloBusy||soloWriting||tradeSubmitting||savingChoice)return toast('저장이 끝나면 나갈 수 있어요.');
  if(!confirmSoloDrafts())return;
 }
 ++tradeRevision;
 closeDayTransition();clearGameDrafts();leagueDesk=null;token='';S=null;authMode='join';joinCode='';
 soloUrl(false);render();window.scrollTo(0,0);
}
function soloButton(){
 const d=S.room.day;
 return `<button type="button" class="btn dark sm solo-next" onclick="nextSolo()">${d===23?'최종 결산 보기':d%6===5?'다음 날 · 실적 발표':'다음 날'} ${icon('arrow')}</button>`;
}
async function nextSolo(){
 if(!isSolo()||soloBusy||savingChoice||tradeSubmitting||S.room.phase!=='trading')return;
 const day=S.room.day;
 if(soloWriting)return toast('앞선 선택을 저장하고 있어요.');
 if(!confirmSoloDrafts())return;
 if(day===23&&!confirm('마지막 주문을 마쳤나요? 24일차 가격으로 모두 정산해요.'))return;
 const owner=token;
 ++tradeRevision;soloBusy=true;savingChoice=true;
 const finish=soloLoading(day===23?'마지막 거래를 정산하고 있어요…':day%6===5?'분기 실적을 발표하고 있어요…':(day+1)+'일차 · AI의 선택을 확인하고 있어요…');
 try{
  const next=await api('/solo/next',{method:'POST'});
  if(token!==owner)return;
  if(next.room?.code!==S.room.code||next.room.day!==day+1)throw Error('날짜가 바뀌었어요. 현재 시장을 다시 확인할게요.');
  clearGameDrafts();leagueDesk=null;
  tab='home';S=next;rememberSolo();leagueTone('news');syncClassClock(S.progression);
  render();window.scrollTo(0,0);
 }catch(e){
  if(token===owner){
   await refresh();
   if(S?.room.day===day)toast(e instanceof TypeError?'연결이 끊겼어요. 새로고침해서 진행 상태를 확인해 주세요.':e.message);
  }
 }finally{soloBusy=false;savingChoice=false;finish()}
}
const soloColors={me:'#087965',haru:'#3662bd',moa:'#9359ae',flash:'#d27a23'};
function soloTable(){
 const list=[{name:'나',id:'me',net:S.player.net,history:S.values.map(v=>v.net)},...S.league.bots].sort((a,b)=>b.net-a.net);
 return list.map((v,i)=>({...v,rank:1+list.filter(x=>x.net>v.net).length,tied:list.some((x,j)=>j!==i&&x.net===v.net)}))
}
function soloScores(){
 const list=soloTable(),self=list.find(x=>x.id==='me'),gap=list[0].net-self.net;
 const chase=S.room.day===1&&!S.orders.length?'24일차에 총자산이 가장 많으면 우승해요.':
  gap?'1위와 '+money(gap)+' 차이':self.tied?'공동 1위예요.':'2위보다 '+money(self.net-list[1].net)+' 앞서고 있어요.';
 return `<section class="solo-score" aria-label="AI 대결 순위"><div class="solo-goal"><b>AI 대결</b><small>${chase}</small></div>
 ${list.map(x=>`<div class="solo-rank ${x.id==='me'?'mine':''}"><span><i style="--who:${soloColors[x.id]}"></i>${x.name} <small>${x.tied?'공동 ':''}${x.rank}위</small></span><strong>${money(x.net)}</strong></div>`).join('')}</section>`;
}
function soloChart(list){
 const series=list.map(p=>({...p,values:[S.room.start_cash,...p.history]}));
 const values=series.flatMap(p=>p.values),lo=Math.min(...values),hi=Math.max(...values),span=Math.max(hi-lo,1);
 const x=i=>18+564*i/24,y=v=>16+136*(hi-v)/span;
 return `<svg class="solo-chart" viewBox="0 0 600 186" role="img" aria-label="시작부터 24일차까지 네 명의 총자산 변화">
 ${[0,6,12,18,24].map(d=>`<path d="M${x(d)} 8V159" stroke="#dce8e3"/><text x="${x(d)}" y="181" text-anchor="middle" fill="#617470" font-size="15">${d?d+'일':'시작'}</text>`).join('')}
 <path d="M18 ${y(S.room.start_cash)}H582" stroke="#8b9f9f" stroke-dasharray="5 6"/>
 ${series.sort((a,b)=>Number(a.id==='me')-Number(b.id==='me')).map(p=>`<polyline fill="none" stroke="${soloColors[p.id]}" stroke-width="${p.id==='me'?4.5:2.5}" stroke-linecap="round" stroke-linejoin="round" points="${p.values.map((v,i)=>x(i)+','+y(v)).join(' ')}"/>`).join('')}</svg>`;
}
function soloResult(){
 const list=soloTable(),r=S.ranking,p=S.player,f=S.finale;
 const title=r.rank===1?(r.tied?'공동 우승!':'AI 대결 우승!'):'최종 '+(r.tied?'공동 ':'')+r.rank+'위';
 const highlights=[...f.highlights.gains.slice(0,1),...f.highlights.reviews.slice(0,1)];
 return `<section class="solo-finish"><div class="solo-result"><div><small>혼자하기　/　24일 결산</small><h2>${title}</h2>
 <strong>${money(p.net)}</strong> <span>${ldelta(p.profit)} · ${pct(p.profit/S.room.start_cash*100)}</span>
 <p>${r.rank===1?'':list[0].name+'보다 '+money(list[0].net-p.net)+' 적었어요. '}마지막 시세에 모두 팔고 이자와 수수료를 반영했어요.</p></div>
 <div><button class="btn" id="solo-replay" onclick="startSolo(true)">한 판 더 ${icon('arrow')}</button><button class="text-btn" onclick="leaveSolo()">처음으로</button></div></div>
 <div class="solo-board"><div><h3>최종 순위</h3>
 ${list.map(v=>`<div class="solo-place ${v.id==='me'?'mine':''}"><span>${v.tied?'공동 ':''}${v.rank}위</span><b><i style="--who:${soloColors[v.id]}"></i>${v.name}</b><strong>${money(v.net)}</strong><small>${pct((v.net/S.room.start_cash-1)*100)}</small></div>`).join('')}</div>
 <div><h3>총자산 변화 <small>시작 자금 ${money(S.room.start_cash)}</small></h3>${soloChart(list)}</div></div>
 ${highlights.length?`<div class="finale-highlights">${highlights.map(v=>finaleInvestmentCard(v,v.profit>=0,0)).join('')}</div>`:''}
 <div class="solo-links"><button class="lg-option" onclick="go('journal')">내 투자 기록</button><button class="lg-option" onclick="go('portfolio')">자산 내역</button><button class="lg-option" onclick="go('earnings')">분기 실적</button></div></section>`;
}
