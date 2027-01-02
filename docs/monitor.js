'use strict';
const $=id=>document.getElementById(id), fuels={gas:'휘발유',diesel:'경유',lpg:'LPG'};
const brandNames={AD:'ex-OIL',SK:'SK에너지',GS:'GS칼텍스',S:'S-OIL',HD:'HD현대오일뱅크',RTE:'자영알뜰',NHO:'농협알뜰',ETC:'자가상표'};
const brandName=b=>brandNames[b]||(b?'기타 ('+b+')':'미확인');
const isOther=b=>['SK','GS','S','HD'].includes(b);
const groupOf=x=>x.brand==='AD'?'ex':isOther(x.brand)?'refinery':'unconfirmed';
const valid=(a,k)=>a.filter(x=>Number.isFinite(x[k])&&x[k]>0);
const avg=(a,k)=>{let v=valid(a,k);return v.length?v.reduce((s,x)=>s+x[k],0)/v.length:null};
const fmt=n=>Number.isFinite(n)?n.toLocaleString('ko-KR',{minimumFractionDigits:0,maximumFractionDigits:2}):'—';
const signed=n=>Number.isFinite(n)?(n>0?'+':'')+fmt(n):'—';
const delta=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)?a-b:null;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const table=(h,rows)=>'<table><thead><tr>'+h.map(x=>'<th scope="col">'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+esc(x??'—')+'</td>').join('')+'</tr>').join('')+(rows.length?'':'<tr><td colspan="'+h.length+'">해당 자료 없음</td></tr>')+'</tbody></table>';
let all=[],registry,current;
const labels={all:'전체',ex:'ex-OIL',refinery:'정유사 상표',unconfirmed:'기타·미확인'};
const colors={all:'#1b597c',ex:'#087451',refinery:'#d97736',national:'#828899'};
function rowsFor(d){
  const observed=new Map([...d.stations,...(d.new_stations||[])].map(x=>[x.id,x]));
  return registry.stations.filter(m=>!m.effective||m.effective<=d.date).map(m=>{
    const x=observed.get(m.id);
    const historical=!m.effective&&!x;
    return {...m,...(x||{}),name:(x&&x.name)||m.name,route:(x&&x.route)||m.route,direction:(x&&x.direction)||m.direction,brand:x?x.brand||m.brand:m.brand,ex_id:x?.ex_id||m.ex_id,opinet_id:x?.opinet_id||m.opinet_id,source:x?(x.source||'EX'):null,observed:!!x,historical};
  });
}
function scope(rows,g){return g==='all'?rows:rows.filter(r=>groupOf(r)===g)}
function stats(d,rows,k){let n=d.national[k]?.price,v=valid(rows,k),m=avg(rows,k);return {m,n,count:v.length,above:Number.isFinite(n)?v.filter(x=>x[k]>n).length:null,diff:delta(m,n)}}
function priceDate(row,k,d){return row.price_dates?.[k]||(row.source==='EX'&&Number.isFinite(row[k])?d.date+' (수집일)':'—')}
function status(row,k){return !row.observed?'미수집':!Number.isFinite(row[k])?'가격 결측':'가격 확보'}
function reportRows(d,rows,k){return ['all','ex','refinery','unconfirmed'].map(g=>{let a=scope(rows,g),s=stats(d,a,k);return [labels[g],a.length,a.filter(x=>x.observed).length,s.count,fmt(s.m),signed(s.diff),fmt(s.above)]})}
const compareHeaders=['구분','관리','수집','유효','평균(원/L)','전국 대비','전국 초과'];
// The printed management report always covers the entire roster, independently of screen filters.
function printRanking(d,rows,k){
 const yesterday=new Date(Date.parse(d.date)-864e5).toISOString().slice(0,10);
 const validPrice=v=>Number.isFinite(v)&&v>0&&v<10000;
 const v=rows.filter(x=>x.observed&&validPrice(x[k])&&(!x.effective||
   (x.source==='EX'&&x.ex_id)||(x.source==='OPINET'&&x.opinet_id&&[d.date,yesterday].includes(x.price_dates?.[k]))));
 const national=d.national[k], n=validPrice(national?.price)&&String(national?.date).replaceAll('-','')===d.date.replaceAll('-','')?national.price:null;
 const tie=(a,b)=>a.id<b.id?-1:a.id>b.id?1:0;
 const low=v.slice().sort((a,b)=>a[k]-b[k]||tie(a,b));
 const high=v.slice().sort((a,b)=>b[k]-a[k]||tie(a,b));
 const above=n===null?null:v.filter(x=>x[k]>n).length;
 const spread=v.length?high[0][k]-low[0][k]:null;
 const ratio=above===null||!v.length?'—':(above/v.length*100).toFixed(1)+'%';
 const cells=x=>x?[x.name,fmt(x[k]),signed(delta(x[k],n))]:['—','—','—'];
 const pairs=Array.from({length:Math.min(10,v.length)},(_,i)=>[i+1,...cells(low[i]),...cells(high[i])]);
 return '<div class="report-ranking" data-fuel="'+k+'"><h3>'+fuels[k]+'</h3><p class="rank-summary">전국 '+fmt(n)+' · 유효 '+v.length+'/'+rows.length+'개소 · 최고−최저 '+fmt(spread)+'원/L · 전국 초과 '+fmt(above)+'개소 ('+ratio+')</p><div class="rank-table">'+table(['순위','최저가 시설','가격','전국 대비','최고가 시설','가격','전국 대비'],pairs)+'</div></div>';
}

function renderChart(d,k){
 let days=Number($('period').value),end=Date.parse(d.date),start=end-(days-1)*864e5;
 let series=all.filter(x=>Date.parse(x.date)>=start&&x.date<=d.date).map(x=>{let r=rowsFor(x);return {date:x.date,all:avg(r,k),ex:avg(scope(r,'ex'),k),refinery:avg(scope(r,'refinery'),k),national:x.national[k]?.price}});
 let keys=['all','ex','refinery','national'],nums=series.flatMap(x=>keys.map(key=>x[key])).filter(Number.isFinite);
 if(!nums.length){$('chart').textContent='유효 자료 없음';return}
 let lo=Math.floor((Math.min(...nums)-5)/10)*10,hi=Math.ceil((Math.max(...nums)+5)/10)*10,X=x=>65+(Date.parse(x.date)-start)/(end-start)*650,Y=v=>190-(v-lo)/(hi-lo)*160;
 let svg='<svg viewBox="0 0 750 230" role="img" aria-label="전체, ex-OIL, 정유사, 전국 유가 추세">';
 for(let i=0;i<=4;i++){let v=lo+(hi-lo)*i/4,y=Y(v);svg+='<path d="M65 '+y+' H715" stroke="#dce5ec"/><text x="5" y="'+(y+4)+'" font-size="12" fill="#536b80">'+fmt(v)+'</text>'}
 for(let key of keys){let last=null;for(let x of series){if(!Number.isFinite(x[key])){last=null;continue}if(last&&Date.parse(x.date)-Date.parse(last.date)===864e5)svg+='<line x1="'+X(last)+'" y1="'+Y(last[key])+'" x2="'+X(x)+'" y2="'+Y(x[key])+'" stroke="'+colors[key]+'" stroke-width="2" '+(key==='national'?'stroke-dasharray="5 3"':'')+'/>';svg+='<circle cx="'+X(x)+'" cy="'+Y(x[key])+'" r="3" fill="'+colors[key]+'"><title>'+esc(x.date)+' '+fmt(x[key])+'</title></circle>';last=x}}
 svg+='<text x="65" y="215" font-size="12">'+new Date(start).toISOString().slice(0,10)+'</text><text x="715" y="215" text-anchor="end" font-size="12">'+esc(d.date)+'</text></svg>';
 $('chart').innerHTML='<div class="legend">'+keys.map(key=>'<span><i style="background:'+colors[key]+'"></i>'+esc(key==='national'?'전국':labels[key])+'</span>').join('')+'</div>'+svg;
 $('trend').innerHTML=table(['날짜','전체','ex-OIL','정유사','전국'],series.slice().reverse().map(x=>[x.date,...keys.map(key=>fmt(x[key]))]));
}
function render(){
 current=all.find(d=>d.date===$('date').value);if(!current)return;
 let d=current,k=$('fuel').value,g=$('group').value,rows=rowsFor(d),a=scope(rows,g),s=stats(d,a,k);
 let prev=all.find(x=>x.date===new Date(Date.parse(d.date)-864e5).toISOString().slice(0,10));
 let p=prev?avg(scope(rowsFor(prev),g),k):null,c=d.coverage||{},pending=c.pending_candidates||[];
 $('status').textContent='보고일 '+d.date+' · 수집 '+d.collected+' · 관리 '+rows.length+'개소 / 자료 '+rows.filter(x=>x.observed).length+'개소';
 $('scopeTitle').textContent=labels[g]+' · 3개 유종 종합 상황판';
 $('metrics').innerHTML=[['관리대상',rows.length],['ex-OIL',scope(rows,'ex').length],['정유사 상표',scope(rows,'refinery').length],['기타·미확인',scope(rows,'unconfirmed').length],['선택범위 수집',a.filter(x=>x.observed).length+' / '+a.length],['선택유종 유효',s.count+' / '+a.length]].map(([l,n])=>'<div class="metric"><span>'+esc(l)+'</span><b>'+esc(n)+'</b></div>').join('');
 $('summary').innerHTML=Object.keys(fuels).map(f=>{let t=stats(d,a,f),prior=prev?avg(scope(rowsFor(prev),g),f):null;return '<div class="fuelcard"><b>'+fuels[f]+'</b><strong>'+fmt(t.m)+' <small>원/L</small></strong>전국 '+fmt(t.n)+' · <span class="'+(t.diff<0?'good':t.diff>0?'bad':'')+'">'+signed(t.diff)+'</span><p class="muted">유효 '+t.count+'/'+a.length+' · 전일 '+signed(delta(t.m,prior))+'<br>전국 기준일 '+esc(d.national[f]?.date||'미확인')+'</p></div>'}).join('');
 $('comparison').innerHTML=table(compareHeaders,reportRows(d,rows,k));
 $('brandTable').innerHTML=table(['상표','관리','유효','평균(원/L)','전국 대비'],Array.from(new Set(rows.map(x=>x.brand||''))).sort((x,y)=>x==='AD'?-1:y==='AD'?1:brandName(x).localeCompare(brandName(y))).map(b=>{let z=rows.filter(x=>(x.brand||'')===b),t=stats(d,z,k);return [brandName(b),z.length,t.count,fmt(t.m),signed(t.diff)]}));
 let ex=avg(scope(rows,'ex'),k),ref=avg(scope(rows,'refinery'),k);
 $('gap').textContent='ex-OIL − 정유사 상표: '+signed(delta(ex,ref))+' 원/L · '+fuels[k];
 $('competition').innerHTML=table(['유종','전국 대비 원/L','전국 대비 %','전국 초과','유효'],Object.keys(fuels).map(f=>{let t=stats(d,a,f);return [fuels[f],signed(t.diff),Number.isFinite(t.diff)&&t.n>0?signed(t.diff/t.n*100)+'%':'—',fmt(t.above),t.count]}));
 let above=Number.isFinite(s.n)?valid(a,k).filter(x=>x[k]>s.n).sort((x,y)=>y[k]-x[k]):[];
 $('above').innerHTML=table(['주유소','상표','노선','가격','전국 대비'],above.map(x=>[x.name,brandName(x.brand),x.route,fmt(x[k]),signed(x[k]-s.n)]));
 let groups=new Map();for(let x of a){let r=x.route||'미확인';if(!groups.has(r))groups.set(r,[]);groups.get(r).push(x)}
 $('routes').innerHTML=table(['노선','관리','수집','유효','평균'],Array.from(groups,([r,v])=>[r,v.length,v.filter(x=>x.observed).length,valid(v,k).length,fmt(avg(v,k))]));
 let sorted=valid(a,k).slice().sort((x,y)=>x[k]-y[k]);for(let [id,v] of [['low',sorted.slice(0,10)],['high',sorted.slice(-10).reverse()]])$(id).innerHTML=table([id==='low'?'최저가':'최고가','상표','원/L'],v.map(x=>[x.name,brandName(x.brand),fmt(x[k])]));
 let q=$('q').value.trim().toLowerCase(),filter=$('dataFilter').value;
 let visible=a.filter(x=>[x.name,x.route,x.direction,x.id,x.ex_id,x.opinet_id,brandName(x.brand)].join(' ').toLowerCase().includes(q)&&(filter==='all'||(filter==='missing'&&!Number.isFinite(x[k]))||(filter==='valid'&&Number.isFinite(x[k]))||(filter==='new'&&x.effective)));
 $('stationCount').textContent=visible.length+'개소 표시 · '+labels[g];
 $('stations').innerHTML=table(['주유소','노선','방향','상표','휘발유','경유','LPG','출처','선택유종 기준','수집상태'],visible.map(x=>[x.name,x.route,x.direction,brandName(x.brand),fmt(x.gas),fmt(x.diesel),fmt(x.lpg),x.source||'—',priceDate(x,k,d),status(x,k)]));
 let newRows=rows.filter(x=>x.effective);
 $('newstations').innerHTML=table(['시설','상표','사업자','공사 ID','오피넷 ID','수집상태','참고가격(통계 제외)'],newRows.map(x=>[x.name,brandName(x.brand),x.operator||'미확인',x.ex_id||'미확인',x.opinet_id||'미확인',status(x,k),x.reference&&x.reference.date<=d.date?x.reference.date+' 휘발유 '+x.reference.gas+' / 경유 '+x.reference.diesel:'—']));
 $('pending').innerHTML=table(['API 후보 코드','시설명','노선','방향','상표','처리'],pending.map(x=>[x.id,x.name||'미확인',x.route||'미확인',x.direction||'미확인',brandName(x.brand),'통계 제외·식별 검증']));
 $('quality').textContent='도로공사 원천 '+(c.source_count??d.stations.length)+'개 · 확정 신규 EX '+(c.new_ex_count??0)+'개 · 오피넷 보완 '+(c.new_opinet_count??0)+'개 · 전체 미수집 '+rows.filter(x=>!x.observed).length+'개 · 선택유종 결측 '+a.filter(x=>!Number.isFinite(x[k])).length+'개';
 $('missing').innerHTML=table(['시설','상표','선택유종 상태'],a.filter(x=>!Number.isFinite(x[k])).map(x=>[x.name,brandName(x.brand),status(x,k)]));
 let cap=rows.filter(x=>x.price_cap!=null).length,mops=rows.filter(x=>x.mops!=null).length;
 $('policy').innerHTML=table(['제도','적용정보 등록','미확정','관리 원칙'],[['유가 최고가격제',cap,rows.length-cap,'개별 계약·기준가격 확인 후 적용'],['MOPS 원가정산',mops,rows.length-mops,'계약 및 공급원가 확보 후 산출']]);
 renderChart(d,k);
 $('printreport').innerHTML='<h1>고속도로 일일 유가 동향</h1><p>보고일 '+esc(d.date)+' | 수집 '+esc(d.collected)+' | 관리 '+rows.length+'개소 / 수집 '+rows.filter(x=>x.observed).length+'개소</p><h2>1. 상표군별 유종 비교 (원/L)</h2>'+Object.keys(fuels).map(f=>'<h3>'+fuels[f]+' · 전국 '+fmt(d.national[f]?.price)+'</h3>'+table(compareHeaders,reportRows(d,rows,f))).join('')+'<h2 class="rank-heading">2. 유종별 최저·최고 판매가격 주유소 현황 (원/L)</h2><p class="rank-note">전체 관리대상 · 유종별 각 10개소(유효가격 기준) · 전국 대비 = 판매가격 − 전국 평균</p>'+printRanking(d,rows,'gas')+'<h2 class="rank-continued">2. 유종별 최저·최고 판매가격 주유소 현황 (계속, 원/L)</h2>'+printRanking(d,rows,'diesel')+printRanking(d,rows,'lpg')+'<p class="rank-note">동일 가격은 시설 ID 오름차순. 초과 비율은 유종별 유효가격 개소수 기준(1자리 반올림). 전국 평균 결측·기준일 불일치 시 격차 및 초과 통계 미표시.</p>'+'<h2>3. 신규 시설 현행화</h2><p class="rank-note">수집상태 기준 유종: '+fuels[k]+'</p>'+table(['시설','상표','수집','공사 ID','오피넷 ID'],newRows.map(x=>[x.name,brandName(x.brand),status(x,k),x.ex_id||'미확인',x.opinet_id||'미확인']))+'<h2>4. 자료 품질</h2><p>'+esc(labels[g])+' · '+fuels[k]+' 기준 / '+esc($('quality').textContent)+'</p>'+table(['미확정 후보','시설명'],pending.map(x=>[x.id,x.name||'미확인']))+'<p>출처: 한국도로공사 OpenAPI, 오피넷. 유효가격 단순 산술평균, 결측 제외. 전국 평균 집계방식과 다를 수 있음. 오피넷 보완가격은 보고일 또는 전일 보고가격만 사용. 참고가격은 통계 제외.</p>';
}
$('print').onclick=()=>{if(current)window.print()};
$('csv').onclick=()=>{if(!current)return;let rows=rowsFor(current);let quote=x=>'"'+String(x??'').replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"';let lines=[['관리 ID','공사 ID','오피넷 ID','주유소','노선','방향','상표','운영사','휘발유','경유','LPG','출처','휘발유 기준','경유 기준','LPG 기준','수집상태'],...rows.map(x=>[x.id,x.ex_id,x.opinet_id,x.name,x.route,x.direction,brandName(x.brand),x.operator,x.gas,x.diesel,x.lpg,x.source,priceDate(x,'gas',current),priceDate(x,'diesel',current),priceDate(x,'lpg',current),x.observed?'수집':'미수집'])];let url=URL.createObjectURL(new Blob(['\ufeff'+lines.map(r=>r.map(quote).join(',')).join('\r\n')],{type:'text/csv'}));let a=document.createElement('a');a.href=url;a.download='EX-OIL-'+current.date+'.csv';a.click();URL.revokeObjectURL(url)};
for(let id of ['date','fuel','group','q','period','dataFilter'])$(id).addEventListener(id==='q'?'input':'change',render);
async function getJSON(path){let r=await fetch(path,{cache:'no-store'});if(!r.ok)throw Error(path+' '+r.status);return r.json()}
(async()=>{try{let [dates,r]=await Promise.all([getJSON('data/index.json'),getJSON('data/registry.json')]);registry=r;if(!dates.length)throw Error('자료 없음');let results=await Promise.allSettled(dates.slice(-90).map(d=>getJSON('data/'+d+'.json')));all=results.filter(x=>x.status==='fulfilled').map(x=>x.value).filter(x=>Array.isArray(x.stations)&&x.national).sort((a,b)=>a.date.localeCompare(b.date));if(!all.length)throw Error('유효 자료 없음');$('date').innerHTML=all.slice().reverse().map(x=>'<option>'+esc(x.date)+'</option>').join('');if(all.length!==results.length)$('loadWarning').textContent='일부 일별 파일을 읽지 못했습니다. 확보된 자료만 표시합니다.';render()}catch(e){$('status').textContent='자료 로딩 실패 · '+e.message;console.error(e)}})();
