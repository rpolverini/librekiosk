const $ = s => document.querySelector(s);
let token = localStorage.getItem('lk_remote_token');
let ws = null, activeMode = 'touch', lastPoint = null, moveQueue = null, padMoved = false;
const send = (action,payload={}) => { if(ws && ws.readyState===WebSocket.OPEN) ws.send(JSON.stringify({action,payload})); };
function setStatus(t){ $('#status').textContent=t; }
function connect(){
  if(!token){ showPair(); return; }
  const scheme = location.protocol === 'https:' ? 'wss:' : 'ws:';
  ws = new WebSocket(`${scheme}//${location.host}/ws`);
  // The token is sent as the first message, never in the URL (URLs end up in logs).
  ws.onopen=()=>{ ws.send(JSON.stringify({auth:token})); $('#remotePanel').classList.remove('hidden'); $('#pairPanel').classList.add('hidden'); setStatus('Conectado'); };
  ws.onclose=e=>{
    if(e.code===4401){ token=null; localStorage.removeItem('lk_remote_token'); showPair(); return; }  // expired or revoked
    setStatus('Desconectado'); if(token){ setTimeout(()=>{ if(token) connect(); },1800); } };
  ws.onerror=()=>setStatus('No se pudo conectar');
}
function showPair(){ $('#pairPanel').classList.remove('hidden'); $('#remotePanel').classList.add('hidden'); }
async function pair(){
  const code = new URLSearchParams(location.search).get('pair');
  const pin = $('#pin').value.trim();
  if(!code){ $('#pairError').textContent='Falta el código de emparejamiento. Volvé a escanear el QR del televisor.'; return; }
  try{
    const r=await fetch('/api/pair',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code,pin})});
    const data=await r.json(); if(!r.ok) throw new Error(data.detail||'No se pudo emparejar');
    token=data.token; localStorage.setItem('lk_remote_token',token); history.replaceState({},'',location.pathname); connect();
  }catch(e){ $('#pairError').textContent=e.message; }
}
$('#pairBtn').addEventListener('click',pair);
$('#pin').addEventListener('keydown',e=>{if(e.key==='Enter')pair();});
fetch('/api/features').then(r=>r.json()).then(f=>{
  const tabs=[['touch','touchpad'],['dpad','dpad'],['keyboard','keyboard']];
  tabs.forEach(([m,k])=>{ if(!f[k]) document.querySelector(`.tabs [data-mode=${m}]`).classList.add('hidden'); });
  if(f.power_buttons) $('#powerRow').classList.remove('hidden');
  if(!f.pin_required) $('#pin').classList.add('hidden');
  const first=tabs.find(([,k])=>f[k]); if(first) document.querySelector(`.tabs [data-mode=${first[0]}]`).click();
}).catch(()=>{});
if(new URLSearchParams(location.search).has('pair')) showPair(); else if(token) connect(); else showPair();

document.querySelectorAll('.tabs button').forEach(b=>b.addEventListener('click',()=>{
  activeMode=b.dataset.mode;
  document.querySelectorAll('.tabs button').forEach(x=>x.classList.toggle('active',x===b));
  $('#touchMode').classList.toggle('hidden',activeMode!=='touch');
  $('#dpadMode').classList.toggle('hidden',activeMode!=='dpad');
  $('#keyboardMode').classList.toggle('hidden',activeMode!=='keyboard');
}));
document.querySelectorAll('[data-key]').forEach(b=>b.addEventListener('click',()=>send('keyboard.key',{key:b.dataset.key})));
document.querySelectorAll('[data-click]').forEach(b=>b.addEventListener('click',()=>send('mouse.click',{button:Number(b.dataset.click)})));
document.querySelectorAll('[data-scroll]').forEach(b=>b.addEventListener('click',()=>send('mouse.scroll',{direction:b.dataset.scroll,amount:3})));
document.querySelectorAll('[data-action]').forEach(b=>b.addEventListener('click',()=>{if(b.dataset.confirm&&!confirm(b.dataset.confirm))return;send(b.dataset.action,{direction:b.dataset.direction});}));
$('#sendText').addEventListener('click',()=>send('keyboard.text',{text:$('#textInput').value}));
$('#sendUrl').addEventListener('click',()=>send('browser.url',{url:$('#textInput').value}));
$('#overlayBtn').addEventListener('click',()=>send('overlay.toggle'));
$('#disconnect').addEventListener('click',async()=>{try{await fetch('/api/unpair',{method:'POST',headers:{Authorization:`Bearer ${token}`}})}catch{};token=null;localStorage.removeItem('lk_remote_token');if(ws)ws.close();showPair();});
const pad=$('#pad');
pad.addEventListener('pointerdown',e=>{lastPoint={x:e.clientX,y:e.clientY};padMoved=false;pad.setPointerCapture(e.pointerId);});
pad.addEventListener('pointermove',e=>{if(!lastPoint)return;const dx=e.clientX-lastPoint.x,dy=e.clientY-lastPoint.y;if(Math.abs(dx)+Math.abs(dy)>3)padMoved=true;lastPoint={x:e.clientX,y:e.clientY};if(moveQueue){moveQueue.dx+=dx*1.5;moveQueue.dy+=dy*1.5;}else{moveQueue={dx:dx*1.5,dy:dy*1.5};setTimeout(()=>{if(moveQueue){send('mouse.move',{dx:Math.round(moveQueue.dx),dy:Math.round(moveQueue.dy)});moveQueue=null;}},16);}});
const stop=()=>{lastPoint=null};pad.addEventListener('pointerup',stop);pad.addEventListener('pointercancel',stop);
pad.addEventListener('click',()=>{if(!padMoved)send('mouse.click',{button:1});});
