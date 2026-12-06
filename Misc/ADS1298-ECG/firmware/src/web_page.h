// ECG12 web page, served at http://192.168.4.1 by the device itself (no internet needed).
#pragma once
static const char WEB_PAGE[] = R"HTML(<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ECG12</title>
<style>
body{margin:0;font:14px system-ui,sans-serif;color:#222;background:#fff}
header{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;padding:6px 8px;background:#f2f2f2;border-bottom:1px solid #ccc}
.chip{display:inline-block;min-width:22px;text-align:center;padding:2px 4px;margin:1px;border-radius:4px;background:#1a8a1a;color:#fff;font-weight:600;font-size:12px}
.chip.off{background:#c41e1e}
#hr{font-size:20px;font-weight:700;min-width:90px}
button,select,input{font-size:14px;padding:3px 6px}
#rec{background:#1a5fb4;color:#fff;border:0;border-radius:4px;padding:5px 12px;font-weight:600}
#overlay{display:none;position:fixed;inset:0;background:rgba(150,0,0,.94);color:#fff;font-size:26px;text-align:center;padding:25vh 20px 0}
#selfbad{display:none;background:#c41e1e;color:#fff;padding:6px 10px;font-weight:600}
#info{font-size:12px;color:#555;padding:4px 8px}
canvas{display:block;width:100%}
</style></head><body>
<header>
<b>ECG12</b><span id="hr">HR --</span><span id="bat">battery --</span><span id="leads"></span>
<label>Filter <select id="mode"><option value="m" selected>Monitor 0.5-40 Hz</option><option value="d">Diagnostic 0.05-150 Hz</option></select></label>
<label>Mains <select id="notch"><option value="50" selected>50 Hz</option><option value="60">60 Hz</option><option value="0">off</option></select></label>
<label>Gain <select id="gain"><option value="5">5</option><option value="10" selected>10</option><option value="20">20</option></select> mm/mV</label>
<input id="pid" placeholder="Patient ID" size="12">
<button id="rec">Record 10 s</button><button id="live" style="display:none">Back to live</button>
<button id="csv" style="display:none">Download CSV</button><button id="png" style="display:none">Download image</button>
<span id="msg"></span>
</header>
<div id="selfbad">Self-test FAILED: this unit may give wrong readings. Do not use it for diagnosis.</div>
<canvas id="cv"></canvas>
<div id="info"></div>
<div id="overlay">USB cable connected.<br>Unplug it before measuring a person.<br><small>The ECG does not measure while USB is plugged in (electrical safety).</small></div>
<script>
'use strict';
const FS=500,N=FS*10,UV=2.4/8388607/6*1e6;
const LEADS=['I','II','III','aVR','aVL','aVF','V1','V2','V3','V4','V5','V6'];
const ELEC=['RA','LA','LL','V1','V2','V3','V4','V5','V6'];
// ADS1298 channels: 0 V6, 1 I (LA-RA), 2 II (LL-RA), 3 V2, 4 V3, 5 V4, 6 V5, 7 V1
const LAYOUT=[['I','aVR','V1','V4'],['II','aVL','V2','V5'],['III','aVF','V3','V6']];
const $=id=>document.getElementById(id);
let lead=LEADS.map(()=>new Float32Array(N)),raw=[...Array(8)].map(()=>new Float32Array(N));
let wp=0,total=0,lastSeq=-1,dropped=0,frozen=null,recStart=-1,lastBtn=-1,status={};
let filt=[],needInit=true;

function bq(type,f0,Q){const w=2*Math.PI*f0/FS,c=Math.cos(w),s=Math.sin(w),a=s/(2*Q),a0=1+a;let b0,b1,b2;
 if(type==='lp'){b0=(1-c)/2;b1=1-c;b2=b0}else if(type==='hp'){b0=(1+c)/2;b1=-(1+c);b2=b0}else{b0=1;b1=-2*c;b2=1}
 return{t:type,b0:b0/a0,b1:b1/a0,b2:b2/a0,a1:-2*c/a0,a2:(1-a)/a0,z1:0,z2:0}}
function step(f,x){const y=f.b0*x+f.z1;f.z1=f.b1*x-f.a1*y+f.z2;f.z2=f.b2*x-f.a2*y;return y}
function makeFilters(){const d=$('mode').value==='d',n=+$('notch').value;
 filt=[...Array(8)].map(()=>{const ch=[bq('hp',d?0.05:0.5,0.7071),bq('lp',d?150:40,0.7071)];if(n)ch.push(bq('notch',n,8));return ch});
 needInit=true}
function initFilters(x){filt.forEach((ch,c)=>{const f=ch[0];f.z1=-f.b0*x[c];f.z2=f.b2*x[c]})}  // HP starts at its DC steady state
['mode','notch'].forEach(id=>$(id).onchange=makeFilters);makeFilters();

// QRS detection on lead II: 5-15 Hz band, squared slope, adaptive threshold, 250 ms refractory
const qrsF=[bq('hp',5,0.7071),bq('lp',15,0.7071)];let qPrev=0,qPeak=0,qLast=-1e9,rr=[];
function qrs(v){let y=step(qrsF[1],step(qrsF[0],v));const e=(y-qPrev)**2;qPrev=y;qPeak*=0.999;
 if(e>qPeak)qPeak=e;if(e>0.35*qPeak&&total-qLast>0.25*FS&&qPeak>1){if(qLast>0){const r=(total-qLast)/FS;if(r<2.5){rr.push(r);if(rr.length>8)rr.shift()}}qLast=total}}
function hr(){if(total-qLast>3*FS||rr.length<3)return'--';const s=[...rr].sort((a,b)=>a-b);return Math.round(60/s[s.length>>1])}

function sample(codes){
 const x=codes.map(v=>v*UV);if(needInit){initFilters(x);needInit=false}
 const f=x.map((v,c)=>filt[c].reduce((a,q)=>step(q,a),v));
 const I=f[1],II=f[2],vals=[I,II,II-I,-(I+II)/2,I-II/2,II-I/2,f[7],f[3],f[4],f[5],f[6],f[0]];
 for(let k=0;k<12;k++)lead[k][wp]=vals[k];for(let c=0;c<8;c++)raw[c][wp]=x[c];
 qrs(II);wp=(wp+1)%N;total++;
 if(recStart>=0&&total-recStart>=N)freeze();
}

const es=new EventSource('/stream');
es.onmessage=e=>{const s=atob(e.data),u=new Uint8Array(s.length);for(let i=0;i<s.length;i++)u[i]=s.charCodeAt(i);
 const seq=(u[0]|u[1]<<8|u[2]<<16|u[3]<<24)>>>0,n=u[4];
 if(lastSeq>=0&&seq!==lastSeq){dropped+=Math.max(0,seq-lastSeq);needInit=true}lastSeq=seq+n;
 for(let i=0,o=5;i<n;i++,o+=27){const c=new Array(8);for(let k=0;k<8;k++){const p=o+3+3*k;let v=u[p]<<16|u[p+1]<<8|u[p+2];if(v&0x800000)v-=0x1000000;c[k]=v}sample(c)}};
es.addEventListener('st',e=>{status=JSON.parse(e.data);const s=status;
 $('overlay').style.display=s.st==='usb'?'block':'none';
 $('bat').textContent='battery '+s.pct+'% ('+s.bat.toFixed(2)+' V)'+(s.st==='lowbat'?' - CHARGE ME':'');
 $('leads').innerHTML=ELEC.map((n,i)=>'<span class="chip'+((s.lo>>i)&1?' off':'')+'">'+n+'</span>').join('');
 $('selfbad').style.display=s.self.done&&!s.self.ok?'block':'none';
 $('info').textContent='fw '+s.fw+' | state '+s.st+' | self-test '+(s.self.done?(s.self.ok?'passed':'FAILED'):'-')+
  ' (noise uVpp '+s.self.noise.join(' ')+'; test mVpp '+s.self.test.join(' ')+') | dropped samples '+dropped+
  ' | Not a diagnosis: recordings must be reviewed by a qualified clinician.';
 if(lastBtn>=0&&s.btn!==lastBtn)startRec();lastBtn=s.btn;
 if(s.lo&&recStart>=0)$('msg').textContent='Recording... electrode off: '+ELEC.filter((n,i)=>(s.lo>>i)&1).join(' ')});
es.onerror=()=>{$('msg').textContent='connection lost, retrying...'};

function startRec(){if(frozen)showLive();recStart=total;$('msg').textContent='Recording 10 s... keep still'}
function freeze(){recStart=-1;const rot=a=>{const o=new Float32Array(N);o.set(a.subarray(wp));o.set(a.subarray(0,wp),N-wp);return o};
 frozen={lead:lead.map(rot),raw:raw.map(rot),t:new Date(),hr:hr(),pid:$('pid').value,mode:$('mode').selectedOptions[0].text,
  notch:$('notch').value,lo:status.lo||0};
 $('msg').textContent='Recorded '+frozen.t.toLocaleString();['live','csv','png'].forEach(i=>$(i).style.display='');$('rec').style.display='none';draw()}
function showLive(){frozen=null;['live','csv','png'].forEach(i=>$(i).style.display='none');$('rec').style.display='';$('msg').textContent=''}
$('rec').onclick=startRec;$('live').onclick=showLive;
function fname(ext){const t=frozen.t,p=n=>String(n).padStart(2,'0');
 return 'ECG_'+(frozen.pid||'unknown').replace(/[^\w-]/g,'_')+'_'+t.getFullYear()+p(t.getMonth()+1)+p(t.getDate())+'_'+p(t.getHours())+p(t.getMinutes())+p(t.getSeconds())+'.'+ext}
function dl(blob,name){const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)}
$('csv').onclick=()=>{const f=frozen,ch=['V6','I','II','V2','V3','V4','V5','V1'];
 let s='# ECG12 recording, patient '+f.pid+', '+f.t.toISOString()+', HR '+f.hr+', filter '+f.mode+', notch '+f.notch+', 500 SPS, values in uV\n';
 s+='t_s,'+ch.map(c=>'raw_'+c).join(',')+','+LEADS.join(',')+'\n';
 for(let i=0;i<N;i++){s+=(i/FS).toFixed(3);for(let c=0;c<8;c++)s+=','+f.raw[c][i].toFixed(1);for(let k=0;k<12;k++)s+=','+f.lead[k][i].toFixed(1);s+='\n'}
 dl(new Blob([s],{type:'text/csv'}),fname('csv'))};
$('png').onclick=()=>$('cv').toBlob(b=>dl(b,fname('png')));

const cv=$('cv'),ctx=cv.getContext('2d');
function draw(){
 const W=cv.clientWidth*devicePixelRatio,mm=W/255,H=Math.round(mm*(frozen?140:128));
 if(cv.width!==W||cv.height!==H){cv.width=W;cv.height=H}
 ctx.fillStyle='#fff';ctx.fillRect(0,0,W,H);
 const x0=2.5*mm,top=frozen?12*mm:0,rowH=29*mm,g=+$('gain').value;
 ctx.lineWidth=1;for(let i=0;i*mm<=W;i++){if(mm<3&&i%5)continue;ctx.strokeStyle=i%5?'#f6d0d0':'#eaa0a0';ctx.beginPath();ctx.moveTo(i*mm,top);ctx.lineTo(i*mm,H);ctx.stroke()}
 for(let j=0;top+j*mm<=H;j++){if(mm<3&&j%5)continue;ctx.strokeStyle=j%5?'#f6d0d0':'#eaa0a0';ctx.beginPath();ctx.moveTo(0,top+j*mm);ctx.lineTo(W,top+j*mm);ctx.stroke()}
 const L=frozen?frozen.lead:lead,live=!frozen,px=2.5*mm/FS*10;   // 25 mm/s
 ctx.strokeStyle='#000';ctx.lineWidth=Math.max(1,mm*0.25);ctx.fillStyle='#000';ctx.font=Math.round(3.5*mm)+'px sans-serif';
 function trace(k,i0,i1,yc){ctx.beginPath();let pen=false;for(let i=i0;i<i1;i++){
  if(live&&((i-wp+N)%N)<FS*0.15){pen=false;continue}
  const x=x0+i*px,y=yc-L[k][i]/1000*g*mm;pen?ctx.lineTo(x,y):ctx.moveTo(x,y);pen=true}ctx.stroke()}
 LAYOUT.forEach((row,r)=>row.forEach((name,c)=>{const yc=top+rowH*(r+0.5)+2*mm,i0=c*N/4;trace(LEADS.indexOf(name),i0,i0+N/4,yc);ctx.fillText(name,x0+i0*px+mm,top+rowH*r+5*mm)}));
 const yr=top+rowH*3.5+2*mm;trace(1,0,N,yr);ctx.fillText('II',x0+mm,top+rowH*3+5*mm);
 // 1 mV calibration pulse
 ctx.beginPath();ctx.moveTo(0,yr);ctx.lineTo(0.5*mm,yr);ctx.lineTo(0.5*mm,yr-g*mm);ctx.lineTo(2*mm,yr-g*mm);ctx.lineTo(2*mm,yr);ctx.stroke();
 if(frozen){ctx.font=Math.round(3.2*mm)+'px sans-serif';
  ctx.fillText('Patient: '+(frozen.pid||'-')+'    '+frozen.t.toLocaleString()+'    HR '+frozen.hr+' bpm    25 mm/s  '+g+' mm/mV    '+frozen.mode+(frozen.notch!=='0'?', notch '+frozen.notch+' Hz':''),2*mm,5*mm);
  ctx.fillText('ECG12 open-hardware ECG. Not a diagnosis: must be reviewed by a qualified clinician.'+(frozen.lo?'  WARNING: electrode(s) off during recording: '+ELEC.filter((n,i)=>(frozen.lo>>i)&1).join(' '):''),2*mm,10*mm)}
}
$('gain').onchange=()=>frozen&&draw();
setInterval(()=>{if(!frozen)draw();$('hr').textContent='HR '+hr()},66);
</script></body></html>)HTML";
