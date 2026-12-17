const $=id=>document.getElementById(id),kind=document.body.className,M=kind=='magic',G=['fist','open_palm','victory','thumb_up','thumb_down'],N=['蓄能','火球','冰冻','治愈','防御'],H=['握拳','张掌','剪刀手','赞','倒赞'],C=['#ffe095','#ff8761','#7deeff','#64ffb9','#bba1ff'];
document.querySelector('main').innerHTML='<header><b>'+document.title+'</b><div class="row"><span class="chip" id="status">加载 Python 中…</span>'+(M?'':'<select id="mode"><option>红方 · 进攻</option><option>红方 · 生存</option><option>红方 · 收集</option></select><button id="step">单步</button>')+'<button id="play">开始</button><button id="reset">重新开始</button></div></header><nav id="nav"></nav><div class="wrap"><div id="left"><div class="panel arena"><div id="load"></div><div class="bar" id="hud"></div><canvas id="screen"></canvas><div class="bar" id="log"></div></div>'+(M?'<div class="tools">'+N.map((s,i)=>'<button style="--c:'+C[i]+'">'+(i+1)+' · '+H[i]+'<b>'+s+'</b><small>'+(i?'消耗 '+[0,20,30,40,35][i]:'长按恢复')+'</small><i></i></button>').join('')+'</div>':'<p class="dim">✚ 医疗包　ϟ 电池　▲ 攻击强化　⬡ 护盾　◆ 水晶</p>')+'</div><div id="aside"></div></div>';
$('editor')||$(M?'left':'aside').insertAdjacentHTML('beforeend','<section id="editor" class="panel"><div class="bar" style="padding:0"><h2 id="title"></h2><small>Python · '+(M?'施法规则':'蓝方策略')+'</small></div><p id="goal"></p><textarea spellcheck="false" id="code" aria-label="Python"></textarea><div id="lib" class="row"></div><div class="actions"><button class="go" id="apply">运行代码</button><button id="check">测评</button><button id="hint">提示</button><button id="restore">还原练习</button><button id="teacher">教师演示</button></div><div id="info" role="status"></div><details id="entry"><summary>查看主函数</summary><pre></pre></details><div hidden id="demo"><pre></pre><button id="answer">填入示例</button> <button id="mistake">试试错误示例</button></div></section>');
const cv=$('screen'),x=cv.getContext('2d'),code=$('code'),pic={};
cv.width=M?1010:840;cv.height=M?338:840;
for(let k of M?['sky','wizard','crystal',0,1,2]:['blue','red']){let im=pic[k]=new Image();im.onload=draw;im.src=k+'.png'}
let state,n=8,tasks,worker,busy=false,ready=false,run=false,timer,queue,raw=-1,score=0,hold=-1,until=0,last=0,dirty=false,ended=false,cam=false;
const info=(s,b=false)=>{$('info').textContent=s;$('info').className=b?'error':''}
function pause(b){run=!b;$('play').textContent=ended?'再来一局':run?'暂停':'开始';$('status').textContent=!ready?'正在载入 Python…':ended?'已结束':run?'运行中':'已暂停'}
function boot(){
 worker=new Worker('worker.js');ready=false;busy=false;$('load').hidden=false;
 worker.onerror=()=>fail('引擎加载失败，请刷新重试');
 worker.onmessage=({data:d})=>{
 clearTimeout(timer);busy=false;ready=!d.boot;$('load').hidden=true;
 if(d.error)queue=null;if(queue){let q=queue;queue=null;send(...q);return}
 if(d.error){dirty=true;fail(d.error);return}
 if(M&&!d.time&&state?.time===0&&until>0&&until!==Infinity)until=performance.now()+390;state=d;ended=!!(M?d.end:d.outcome!=null);pause(!run||ended);
 if(d.grades)info(d.grades.map(([a,b,c,o])=>(o?'✓ ':'× ')+a+'　'+b+(o?'':'　预期 '+c)).join('\n'),d.grades.some(v=>!v[3]));
 if(d.grade)info(d.grade);draw()
 }}
function fail(s){pause(true);info(s,true);$('status').textContent='请检查提示'}
function send(cmd,src=''){
 if(busy){if(cmd!='tick'||!M)queue=[cmd,src];return}
 busy=true;
 const i=performance.now()<until?hold:raw;
 worker.postMessage({kind,cmd,n,src,mode:M?0:$('mode').selectedIndex,g:G[i]||'neutral',c:i<0?0:performance.now()<until?1:score,dt:.05});
 timer=setTimeout(()=>{worker.terminate();queue=null;fail(ready?'代码运行超时，请修改后重试':'加载超时，请检查网络后重试');boot()},ready?2500:90000)
}
function execute(cmd){
 if(!code.value.trim())return fail('请先填写函数');
 dirty=false;ended=false;pause(cmd=='check');info(cmd=='check'?'正在测评…':'已提交代码');send(cmd,code.value)
}
$('play').onclick=()=>{if(ended||dirty)execute('reset');else pause(run)};
$('reset').onclick=()=>execute('reset');
if(!M){$('step').onclick=()=>{pause(true);if(dirty){dirty=false;send('apply',code.value)}send('tick')};$('mode').onchange=$('reset').onclick}
for(let id of ['apply','check'])$(id).onclick=()=>execute(id);
code.oninput=()=>{dirty=true;pause(true);info('修改后点击「运行代码」')};
code.onkeydown=e=>{if(e.key=='Tab'){e.preventDefault();insert('    ',false)}};
function insert(v,hole=true){let i=code.value.indexOf('____');if(hole&&i>=0&&code.selectionStart==code.selectionEnd)code.setSelectionRange(i,i+4);code.setRangeText(v,code.selectionStart,code.selectionEnd,'end');code.focus();code.oninput()}
const lib=M?Object.fromEntries([...N,'手势','法力','冷却','阈值'].map((s,i)=>[s,['magic.charge_energy()','magic.cast_fireball()','magic.cast_ice()','magic.heal()','magic.shield()','magic.get_gesture()','magic.mana >= 20','magic.ready("fireball")','0.7'][i]])):
{探索:'bot.explore()',攻击:'bot.attack_enemy()',医疗包:'bot.find_health()',电池:'bot.find_energy()',强化:'bot.collect_power()',护盾:'bot.find("shield")',水晶:'bot.find("crystal")',来弹:'bot.bullet_is_coming()',躲避:'bot.dodge()',血量:'bot.hp',能量:'bot.energy',射程:'bot.enemy_in_range()',等待:'bot.wait()',转向:'bot.change_direction()'};
function choose(i){
 n=i;let t=tasks[i];ended=dirty=false;until=0;
 Array.from($('nav').children).forEach((b,j)=>b.classList.toggle('on',j==i));
 $('title').textContent=t.title;$('goal').textContent=t.question+' '+(t.goal||'');
 code.value=(!M&&i==8?t.answer:t.start);$('demo').hidden=true;$('demo').firstChild.textContent=t.answer;
 $('entry').hidden=!t.entry;$('entry').lastChild.textContent=t.entry||'';
 $('lib').replaceChildren();for(let [name,v] of Object.entries(lib)){let b=document.createElement('button');b.textContent=name;b.title=v;b.onclick=()=>insert(v);b.className=(t.skills?.includes(name)||t.start.includes('____')&&t.answer.includes(v)&&!t.start.includes(v))?'pick':'';$('lib').append(b)}
 $('hint').onclick=()=>info(t.hint.replace('左侧','下方'));
 for(let k of ['answer','mistake','restore'])$(k).onclick=()=>{code.value=t[k=='restore'?'start':k];code.oninput()};
 $('teacher').onclick=()=>$('demo').hidden=!$('demo').hidden;
 if(M)$('lab').hidden=i!=7;else $('mode').disabled=i!=8;
 info(code.value.includes('____')?'点击技能填空，或直接输入 Python。':'可修改代码，点击「运行代码」生效。');
 dirty=code.value.includes('____');pause(M||i!=8);send('reset')
}
boot();
fetch(kind+'.json').then(r=>r.json()).then(({tasks:a,initial})=>{state=initial;draw();tasks=a;a.forEach((t,i)=>{let b=document.createElement('button');b.innerHTML='<span>0'+(i+1)+'</span>'+t.title;b.onclick=()=>choose(i);$('nav').append(b)});choose(8)}).catch(e=>fail(String(e)));
setInterval(()=>{if(run&&ready&&!busy&&!document.hidden&&!ended)send('tick')},M?50:420);
function txt(s,a,b,c='#fff',z=21){x.font='bold '+z+'px Microsoft YaHei,sans-serif';x.fillStyle=c;x.textAlign='center';x.fillText(s,a,b)}
function dot(a,b,r,c){x.fillStyle=c;x.beginPath();x.arc(a,b,r,0,7);x.fill()}
function sprite(k,...a){if(pic[k]?.naturalWidth)x.drawImage(pic[k],...a)}
function draw(){
 let d=state;
 if(!M){
 x.clearRect(0,0,840,840);
 for(let i=0;i<15;i++)for(let j=0;j<15;j++){
 let a=j*56,b=i*56,w=d?.grid[i][j];x.fillStyle=w?'#465787':(i+j)%2?'#212f52':'#1c2849';x.beginPath();x.roundRect(a+1,b+1,54,54,7);x.fill();if(w){x.fillStyle='#6576a4';x.fillRect(a+6,b+3,44,5)}}
 if(!d)return;
 for(let [[i,j],k] of d.items){let l=['health','energy','power','shield','crystal'].indexOf(k);txt('✚ϟ▲⬡◆'[l],28+56*j,39+56*i,[C[3],C[0],C[1],C[2],C[4]][l],36)}
 d.units.forEach(({position:[i,j],shield},l)=>{if(shield)dot(28+j*56,28+i*56,34,'#64eaff88');sprite(l?'red':'blue',j*56-10,i*56-10,76,76)});
 for(let [[i,j],dir,,owner] of d.shots)txt('↑→↓←'[dir],28+j*56,39+i*56,owner?'#ff7957':'#8cf9ff',38);
 $('hud').innerHTML=d.units.map((u,i)=>'<strong style="color:'+(i?'#ff9c8f':'#73d9ff')+'">'+(i?'红':'蓝')+'　♥ '+u.hp+'　ϟ '+u.energy+'　◆ '+u.score+'</strong>').join('<span>回合 '+d.turn+'</span>');
 $('log').textContent=ended?['蓝方获胜','红方获胜','平局'][d.outcome]:'蓝方 · '+(d.results[0]||'就绪')+'　 红方 · '+(d.results[1]||'就绪');return
 }
 sprite('sky',0,0);sprite('crystal',-8,122);sprite('wizard',84,94+3*Math.sin(performance.now()/300));
 if(!d)return;
 for(let q of d.enemies){
 let a=202+744*q.x;sprite(q.kind,a-70,132);
 x.fillStyle='#271c35';x.fillRect(a-36,176,72,10);x.fillStyle=C[1];x.fillRect(a-35,177,70*q.hp/q.full,8);
 if(q.frozen){dot(a,226,46,'#6defff88');txt('冻结 '+q.frozen.toFixed(1),a,162,C[2])}else if(q.attack<1.5)txt('即将攻击',a,162,C[1])
 }
 for(let [i,p] of d.shots){let a=202+744*p;dot(a,216,22,C[i]+'70');dot(a,216,14,C[i]);dot(a,216,7,'white')}
 for(let b of d.bolts){let a=62+(140+744*b.origin)*b.remaining/2;dot(a,218,19,'#ff458988');dot(a,218,11,'#ff4272');dot(a,218,5,'white')}
 for(let [p,i,t] of d.effects){x.strokeStyle=C[i];x.lineWidth=4;x.beginPath();x.arc(p?202+744*p:110,215,10+85*(d.time-t),0,7);x.stroke()}
 for(let [s,t,i] of d.feedback)txt(s,70,145-(d.time-t)*45,C[i],28);
 if(d.guard){dot(65,216,72,'#a79bff66');txt('护盾 '+d.guard.toFixed(1),78,117,C[4])}
 if(d.charging)dot(145,212,55,'#ffda6755');
 if(ended){x.fillStyle='#0a102999';x.fillRect(0,0,1010,338);txt(d.end,505,182,C[0],44)}
 $('hud').innerHTML='<strong>♥ 水晶 '+d.hp+'</strong><span style="color:#72ddff">法力 '+Math.floor(d.mana)+'/100</span><span>'+(n==8?'第 '+d.wave+' / 3 波':'练习场')+'</span><span>得分 '+d.score+'</span>';
 $('log').textContent=ended?d.end:!d.time?'点击下方技能或按 1–5 开始，自动瞄准最近的怪物':d.msg;
 document.querySelectorAll('.tools button').forEach((b,i)=>{b.classList.toggle('held',d.act===i);b.lastChild.style.width=(100*d.cd[i]/[1,.6,2,5,6][i])+'%'});
 $('decision').textContent=d.g+' → '+(N[d.act]||'等待手势')+'　阈值 '+d.limit;
}
if(M){
$('aside').innerHTML='<div class="panel" id="camera"><div class="row"><h2>手势识别</h2><button id="cam">开启摄像头</button><select id="layer"><option>原画</option><option selected>21 个关键点</option><option>骨架</option></select></div><div class="lens"><video muted playsinline autoplay></video><canvas id="pts" width="640" height="480"></canvas><div id="cover"><b>✋</b>模拟模式<br>点击技能或按数字键 1–5</div></div><div id="sense">等待输入</div><div id="decision"></div><small id="help">长按握拳蓄能，松开再施法。摄像头画面仅在本机处理。</small></div><div class="panel" id="lab" hidden><h2>识别实验 · 每组 3 次</h2><p>选择目标，点击记录，2 秒后采样。模拟输入请长按。</p><select id="target">'+H.map(h=>'<option>'+h+'</option>').join('')+'</select> <select id="cond"><option>正常</option><option>倾斜</option><option>遮挡</option></select> <button id="take">记录</button><table id="data"></table>阈值 <input id="limit" type="range" min="1" max="100" value="70"><span id="val"></span> <button id="clear">清空</button></div>';
 function press(i){if(ended||dirty&&n!=7){info('请先补全并运行代码');return}hold=i;until=Infinity;last=performance.now();pause(false)}
 function release(){if(until===Infinity)until=Math.max(performance.now(),last+390)}
 document.querySelectorAll('.tools button').forEach((b,i)=>{b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);press(i)};b.onlostpointercapture=release;b.onclick=e=>{if(!e.detail){press(i);release()}}});
 window.onkeydown=e=>{if(e.target!==code&&/^[1-5]$/.test(e.key)&&!e.repeat)press(+e.key-1)};
 window.onkeyup=release;window.onblur=release;
 const video=document.querySelector('video'),ctx=$('pts').getContext('2d');
 let model,stream,prev=-1,records={};
 function stop(){cam=false;stream?.getTracks().forEach(t=>t.stop());video.srcObject=null;raw=-1;score=0;ctx.clearRect(0,0,640,480);$('cover').hidden=false;$('cam').textContent='开启摄像头';stats()}
 function frame(){
 if(!cam)return;
 if(video.readyState>=2&&video.currentTime!=prev){
 prev=video.currentTime;let result=model.recognizeForVideo(video,performance.now()),item=result.gestures[0]?.[0];
 raw=['Closed_Fist','Open_Palm','Victory','Thumb_Up','Thumb_Down'].indexOf(item?.categoryName);score=item?.score||0;
 ctx.clearRect(0,0,640,480);let l=$('layer').selectedIndex;video.style.opacity=l==2?0:1;
 if(l&&result.landmarks.length){let p=result.landmarks[0].map(q=>[640*(1-q.x),480*q.y]);ctx.strokeStyle='#6affdc';ctx.lineWidth=3;for(let path of [[0,1,2,3,4],[0,5,6,7,8],[5,9,10,11,12],[9,13,14,15,16],[13,17,18,19,20],[0,17]]){ctx.beginPath();for(let i of path)ctx.lineTo(...p[i]);ctx.stroke()}for(let a of p){ctx.fillStyle='#ffe79a';ctx.beginPath();ctx.arc(...a,5,0,7);ctx.fill()}}
 }
 requestAnimationFrame(frame)
 }
 $('cam').onclick=async()=>{
 if(cam)return stop();
 $('cam').disabled=true;$('help').textContent='正在加载识别模型…';
 try{
 const root='https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.22-rc.20250304';
 if(!model){const {GestureRecognizer,FilesetResolver}=await import(root+'/vision_bundle.mjs');model=await GestureRecognizer.createFromOptions(await FilesetResolver.forVisionTasks(root+'/wasm'),{baseOptions:{modelAssetPath:'https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task'},runningMode:'VIDEO',numHands:1})}
 stream=await navigator.mediaDevices.getUserMedia({video:{width:640,height:480},audio:false});video.srcObject=stream;await video.play();cam=true;$('cover').hidden=true;$('cam').textContent='关闭摄像头';$('help').textContent='保持手势约 0.2 秒。松手后可再次释放。';stats();frame();if(!dirty)pause(false)
 }catch(e){stop();$('help').textContent='请检查模型网络连接与相机权限，可继续模拟。 '+e.name}finally{$('cam').disabled=false}
 };
 window.onpagehide=stop;
 const key=k=>[cam,$('target').selectedIndex,k].join('-');
 $('target').selectedIndex=1;
 function stats(){
 let l=$('limit').value/100;$('val').textContent=l.toFixed(2);
 $('data').innerHTML='<tr><th>条件</th><th>正确</th><th>误判</th><th>漏识</th></tr>'+['正常','倾斜','遮挡'].map((s,k)=>{let v=[0,0,0];for(let [i,c] of records[key(k)]||[])v[i<0||c<l?2:i==$('target').selectedIndex?0:1]++;return '<tr><td>'+s+'</td>'+v.map(a=>'<td>'+a+'</td>').join('')+'</tr>'}).join('')
 }
 $('limit').oninput=$('target').onchange=stats;$('clear').onclick=()=>{records={};stats()};stats();
 $('take').onclick=()=>{let a=records[key($('cond').selectedIndex)]??=[];if(a.length>=3){$('take').textContent='本组已满';setTimeout(()=>$('take').textContent='记录',1000);return}
 $('take').disabled=true;$('take').textContent='准备…';setTimeout(()=>{a.push(cam?[raw,score]:[performance.now()<until?hold:-1,1]);stats();$('take').disabled=false;$('take').textContent='记录'},2000)};
 setInterval(()=>{let sim=performance.now()<until,i=sim?hold:raw;$('sense').textContent=(sim||!cam?'模拟':'相机')+' · '+(H[i]||'等待手势')+'　'+(i>=0?'置信度 '+(sim?1:score).toFixed(2):'')},100)
}

