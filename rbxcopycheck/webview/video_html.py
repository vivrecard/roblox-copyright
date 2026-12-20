"""영상 대조 창의 화면(HTML, CSS, JS). YouTube 공식 임베드 플레이어 2개를 나란히 둔다."""

VIDEO_HTML = r"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>영상 대조</title><style>
body{font:14px system-ui,'Malgun Gothic',sans-serif;margin:0;padding:10px;background:#f6f6f8;color:#222}
.row{display:flex;gap:10px}.col{flex:1;min-width:0;background:#fff;border:1px solid #ccd;border-radius:6px;padding:8px}
h3{margin:0 0 6px;font-size:14px}input[type=text]{width:100%;box-sizing:border-box;padding:5px}
button{padding:5px 10px;margin:3px 3px 3px 0;cursor:pointer}.pl{aspect-ratio:16/9;background:#000;margin-top:6px}.pl iframe{width:100%;height:100%}
.hint{color:#666;font-size:12px;margin:4px 0}#msg{color:#b00;min-height:18px}#marks div{padding:2px 0;border-bottom:1px solid #eee}
.ck{display:grid;grid-template-columns:1fr 1fr;gap:2px 12px}.bar{margin:8px 0;padding:8px;background:#fff;border:1px solid #ccd;border-radius:6px}
</style></head><body>
<div class="hint">YouTube 공식 플레이어로 두 영상을 프로그램 안에서 나란히 재생합니다. 영상 주소를 붙여넣고 [불러오기]를 누르세요(검색 버튼은 주소 찾기용으로 기본 브라우저를 엽니다).
같은 장면에서 [같은 장면 표시]를 누르면 두 영상의 시각이 기록됩니다. 영상은 내려받거나 자동 분석하지 않으며, 판단은 직접 보고 합니다.</div>
<div class="row">
<div class="col"><h3 id="t_orig"></h3><input type="text" id="u_orig" placeholder="원작 영상 주소(https://www.youtube.com/watch?v=...)">
<button onclick="load('orig')">불러오기</button><button onclick="srch('orig')">YouTube에서 찾기</button><div class="pl"><div id="p_orig"></div></div></div>
<div class="col"><h3 id="t_target"></h3><input type="text" id="u_target" placeholder="의심 게임 영상 주소">
<button onclick="load('target')">불러오기</button><button onclick="srch('target')">YouTube에서 찾기</button><div class="pl"><div id="p_target"></div></div></div></div>
<div class="bar"><button onclick="both('play')">▶ 둘 다 재생</button><button onclick="both('pause')">⏸ 둘 다 일시정지</button>
<button onclick="skip('orig',-5)">원작 -5초</button><button onclick="skip('orig',5)">원작 +5초</button>
<button onclick="skip('target',-5)">의심 -5초</button><button onclick="skip('target',5)">의심 +5초</button>
&nbsp; 메모 <input type="text" id="note" style="width:200px"> <button onclick="mark()"><b>같은 장면 표시</b></button><span id="msg"></span></div>
<div class="row"><div class="col"><h3>같은 장면 기록</h3><div id="marks"></div></div>
<div class="col"><h3>직접 보고 확인한 같은 요소 (확인한 것만 체크)</h3><div class="ck" id="ck"></div>
<p><input type="text" id="memo" placeholder="추가 메모(선택)"></p><button onclick="finish()"><b>근거 저장하고 닫기</b></button> <button onclick="cancel_()">취소</button></div></div>
<script>
const CFG=__CFG__;const P={},V={orig:null,target:null},M=[];let apiReady=false,pending=[];
document.getElementById('t_orig').textContent='원작: '+CFG.orig;document.getElementById('t_target').textContent='의심 게임: '+CFG.target;
document.getElementById('ck').innerHTML=CFG.checklist.map((t,i)=>'<label><input type="checkbox" class="c" value="'+i+'"> '+t.replace(/</g,'&lt;')+'</label>').join('');
const tag=document.createElement('script');tag.src='https://www.youtube.com/iframe_api';document.head.appendChild(tag);
window.onYouTubeIframeAPIReady=()=>{apiReady=true;pending.forEach(f=>f());pending=[]};
const say=t=>document.getElementById('msg').textContent=t;
function vid(u){const m=/(?:youtube\.com\/(?:watch\?(?:[^#]*&)?v=|shorts\/|embed\/)|youtu\.be\/)([A-Za-z0-9_-]{11})/.exec(u||'');return m?m[1]:null}
function load(s){const id=vid(document.getElementById('u_'+s).value.trim());if(!id){say('YouTube 영상 주소가 아닙니다');return}
 const go=()=>{if(P[s]){P[s].loadVideoById(id)}else{P[s]=new YT.Player('p_'+s,{width:'100%',height:'100%',videoId:id,playerVars:{origin:location.origin,playsinline:1},
  events:{onError:e=>say('영상을 재생할 수 없습니다(코드 '+e.data+'). 임베드가 막힌 영상일 수 있어요')}})}V[s]=id;say('')};
 apiReady?go():(pending.push(go),say('플레이어 준비 중... (인터넷 연결 필요)'))}
function srch(s){pywebview.api.search(CFG[s]+' gameplay')}
function both(c){['orig','target'].forEach(s=>{if(P[s]&&P[s][c==='play'?'playVideo':'pauseVideo'])P[s][c==='play'?'playVideo':'pauseVideo']()})}
function skip(s,d){if(P[s]&&P[s].getCurrentTime)P[s].seekTo(Math.max(0,P[s].getCurrentTime()+d),true)}
const fmt=t=>{t=Math.floor(t);const h=Math.floor(t/3600),m=Math.floor(t%3600/60),s=t%60,p=n=>String(n).padStart(2,'0');return h?h+':'+p(m)+':'+p(s):p(m)+':'+p(s)};
function info(s){const p=P[s];if(!p||!p.getVideoData)return null;const d=p.getVideoData();return{id:V[s]||d.video_id,title:d.title||'',t:p.getCurrentTime()}}
function mark(){const o=info('orig'),t=info('target');if(!o||!t){say('두 영상을 모두 불러온 뒤 눌러 주세요');return}
 M.push({orig_id:o.id,target_id:t.id,orig_t:o.t,target_t:t.t,note:document.getElementById('note').value.trim()});
 const d=document.createElement('div');d.textContent='원작 '+fmt(o.t)+' ↔ 의심 '+fmt(t.t)+'  '+M[M.length-1].note;document.getElementById('marks').appendChild(d);say('');}
function pack(){const o=info('orig'),t=info('target');return{videos:{orig:o&&{id:o.id,title:o.title},target:t&&{id:t.id,title:t.title}},marks:M,
 checked_idx:[...document.querySelectorAll('.c:checked')].map(e=>+e.value),note:document.getElementById('memo').value.trim()}}
function finish(){pywebview.api.done(JSON.stringify(pack()))}function cancel_(){pywebview.api.done('')}
</script></body></html>"""
