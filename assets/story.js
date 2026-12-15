(() => {
  'use strict';
  const root = document.querySelector('.round');
  const stage = root.querySelector('.stage');
  const canvas = stage.querySelector('canvas');
  const ctx = canvas.getContext('2d',{alpha:false});
  if (!ctx) return;
  const watch = stage.querySelector('.watch');
  const controls = stage.querySelector('.controls');
  const toggle = controls.querySelector('.toggle');
  const intro = stage.querySelector('.intro');
  const memory = stage.querySelector('.memory');
  const bar = stage.querySelector('.timeline');
  const score = stage.querySelector('.yardage');
  const chapters = Array.from(stage.querySelectorAll('[data-frames]'), el => ({
    el, frames: el.dataset.frames.split(',').map(Number)
  }));
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const clamp = x => Math.max(0,Math.min(1,x));
  function ease(a,b,x) {
    const u = clamp((x-a)/(b-a));
    return u*u*(3-2*u);
  }
  const phone=stage.querySelector('.flight-phone');
  const screens=Array.from(phone.querySelectorAll('img'));
  const shade=stage.querySelector('.cinema-shade');
  const stitches=memory.querySelector('svg');
  const label=memory.querySelector('span');
  const last=479, perSheet=8;
  let top=0, span=0, progress=0, target=0, playing=false, raf=0, failed=false;
  let width=0, height=0, portrait=false, previous=0, direction=1;
  const sheets=new Map();
  const pending=new Set();
  let wanted=[];
  let waitingSince=0;

  function schedule() {
    if (!raf && !failed) raf=requestAnimationFrame(tick);
  }
  // Eight adjacent frames per request. Retain both sides of the playhead
  // so a direction change can paint immediately without another seek.
  function pump() {
    for (const id of wanted) {
      if (pending.size>=3 || failed) break;
      if (pending.has(id) || sheets.has(id)) continue;
      pending.add(id);
      const url='images/tour/'+String(id).padStart(2,'0')+'.webp';
      const load=()=>{
        const image=new Image();
        image.decoding='async';
        image.src=url;
        return image.decode().then(()=>image);
      };
      const decoded=window.createImageBitmap && location.protocol!=='file:'
        ? fetch(url).then(res=>res.blob()).then(blob=>createImageBitmap(blob)).catch(load)
        : load();
      decoded.then(bitmap=>{
        pending.delete(id);
        if (wanted.includes(id)) sheets.set(id,bitmap);
        else bitmap.close?.();
        schedule();
        pump();
      }).catch(()=>{
        pending.delete(id);
        if (!wanted.includes(id)) return pump();
        failed=true;
        pause();
        watch.hidden=true;
        canvas.hidden=true;
        layout();
      });
    }
  }
  function buffer(frame,goal) {
    const id=Math.floor(frame/perSheet);
    const dest=Math.floor(goal/perSheet);
    const d=direction;
    // As the roll stops, use empty lookahead slots for the return trip.
    const ahead=id+3*d;
    const turn=ahead>59 || ahead<0 ? [id-2*d,id-3*d] : [];
    wanted=[...new Set([id,id+d,dest,id-d,id+2*d,ahead,...turn])]
      .filter(i=>i>=0 && i<60);
    for (const key of sheets.keys()) if (!wanted.includes(key)) {
      sheets.get(key).close?.();
      sheets.delete(key);
    }
    pump();
  }

  // The opening lens moves off-axis. Cancel that shift inside the portrait
  // crop, then hold the ball on the optical axis for the entire climb.
  function center(frame) {
    const t=(frame<18?frame*2:frame<34?36+(frame-18)*15/16:
      frame<70?51+(frame-34)*19/36:70+(frame-70)*.9)/12;
    return frame>=80 ? .5 : .695-.16*ease(1,5,t)-.035*ease(5,7,t);
  }
  function draw(frame,alpha) {
    const sheet=sheets.get(Math.floor(frame/perSheet));
    if (!sheet) return;
    const reveal=portrait?ease(0,32,frame):1;
    const h=Math.max(width*9/16,height*(.49+.51*reveal));
    const w=h*16/9;
    const desired=portrait ? .54-.04*ease(0,34,frame):center(frame);
    const x=Math.max(width-w,Math.min(0,width*desired-w*center(frame)));
    const y=h<height?height-h:(height-h)*(.416+.084*ease(0,35,frame));
    ctx.globalAlpha=alpha;
    ctx.drawImage(sheet,(frame%4)*960,(Math.floor(frame/4)%2)*540,960,540,x,y,w,h);
  }
  // Pulse once where each flight lands. The marks shrink back into the
  // tracked ball before it leaves, in either direction of travel.
  function landing(frame) {
    for (const hit of [106,152,195]) {
      const u=clamp((frame-hit+4)/9);
      if (!u || u===1) continue;
      // Screen-space offsets in the 960x540 master. On the approach
      // the camera leads the ball so the cup stays in view.
      const scale=Math.max(width/960,height/540);
      const r=Math.max(11,scale*10);
      const lead=hit===195;
      const x=width/2+(lead ? -5+3*u : 0)*scale;
      const y=height/2+(lead ? 25+54*u : -5*(1-ease(.45,.72,u)))*scale;
      ctx.lineWidth=1.4;
      ctx.strokeStyle='#fff4ca';
      ctx.globalAlpha=Math.sin(Math.PI*u)*.9;
      ctx.beginPath();
      ctx.arc(x,y,r*(1+.85*u),0,Math.PI*2);
      ctx.stroke();
      ctx.globalAlpha=1;
    }
  }

  function paint(p) {
    progress=p;
    const sample=p*last;
    const frame=sample/2;
    const end=frame>=236;
    const active=frame>1 && !end;
    const enter=ease(0,14,frame), finish=ease(226,238,frame);
    const restore=controls.contains(document.activeElement) && !active;
    intro.inert=active;
    intro.style.opacity=1-enter+finish;
    shade.style.opacity=1-enter;
    stage.style.setProperty('--finish',finish);
    stage.classList.toggle('playing',active);
    stage.classList.toggle('finished',end);
    controls.hidden=!active;
    if (restore) watch.focus({preventScroll:true});
    const title=watch.querySelector('strong');
    const action=end?'Replay the 18th':'Play the 18th';
    if (title.textContent!==action) title.textContent=action;
    bar.style.transform='scaleX('+p+')';
    for (const {el,frames:[a,b,c,d]} of chapters) {
      const rise=ease(a,b,frame), exit=ease(c,d,frame);
      el.style.opacity=rise-exit;
      el.style.visibility=rise>exit?'visible':'hidden';
      el.style.translate='0 '+(1-rise-exit)*16+'px';
    }
    const tour=ease(76,84,frame)-ease(194,201,frame);
    phone.style.opacity=tour;
    phone.style.transform='translateY('+((1-tour)*16)+'px)';
    stage.style.setProperty('--tour',tour);
    for (let i=1;i<screens.length;i++) {
      const cut=chapters[i].frames[0];
      screens[i].style.clipPath='inset('+(100-100*ease(cut-5,cut+5,frame))+'% 0 0)';
    }
    memory.hidden=finish===0;
    memory.inert=!end;
    if (finish) {
      const dx=portrait?0:width*.22*finish;
      const dy=height*(portrait ? .225 : .005)*finish;
      memory.style.transform='translate(-50%,-50%) translate('+dx+'px,'+dy+'px) scale('+finish+')';
      stitches.style.maskImage='conic-gradient(black '+(finish*360)+'deg,transparent 0)';
      label.style.opacity=ease(232,238,frame);
    }
    const distance=end?'Birdie':frame<112?'537 yds':frame<158?'254 yds':frame<201?'107 yds':'20 ft';
    if (score.textContent!==distance) score.textContent=distance;
  }

  function tick(now) {
    raf=0;
    const dt=previous?Math.min(50,now-previous):16;
    previous=now;
    if (!span && !playing) return;
    if (playing) target=Math.min(1,progress+dt/10000);
    const diff=target-progress;
    if (diff) direction=Math.sign(diff);
    let p=playing || Math.abs(diff)<.00015?target:progress+diff*(1-Math.exp(-dt/78));
    // Ease wheel and Page Down steps too. Only seek directly for a jump
    // across most of the film or when a slow request has already stalled us.
    if (!playing && (Math.abs(diff)>.48 || (waitingSince && now-waitingSince>100))) p=target;
    const sample=p*last;
    buffer(sample,target*last);
    if (!sheets.has(Math.floor(sample/perSheet))) {
      if (!waitingSince) waitingSince=now;
      previous=0;
      return; // the decode callback wakes this loop
    }
    waitingSince=0;
    const base=Math.floor(sample);
    if (portrait && sample<34) {
      ctx.globalAlpha=1;
      ctx.fillStyle='#0c1c13';
      ctx.fillRect(0,0,width,height);
    }
    canvas.style.visibility='visible';
    draw(base,1);
    if (sample>base) draw(base+1,sample-base);
    if (portrait && sample<40) {
      const edge=height*.51*(1-ease(0,32,base));
      const feather=ctx.createLinearGradient(0,edge+1,0,edge+height*.23);
      feather.addColorStop(0,'#0c1c13');
      feather.addColorStop(1,'rgba(12,28,19,0)');
      ctx.globalAlpha=1-ease(32,40,sample);
      ctx.fillStyle=feather;
      ctx.fillRect(0,0,width,edge+height*.23);
      ctx.globalAlpha=1;
    }
    landing(sample/2);
    paint(p);
    if (playing) {
      if (span) window.scrollTo({top:top+p*span,behavior:'instant'});
      if (p===1) pause();
    }
    if (playing || p!==target) schedule();
    else previous=0;
  }
  function sync(event) {
    if (playing || !span || failed) return;
    const next=clamp((scrollY-top)/span);
    if (event && next===progress && next===target) return;
    target=next;
    schedule();
  }
  function layout() {
    root.classList.toggle('scrub',!reduced.matches && !failed);
    top=root.getBoundingClientRect().top+scrollY;
    height=stage.offsetHeight;
    width=stage.offsetWidth;
    portrait=width/height<=.92;
    const scale=Math.min(window.devicePixelRatio||1.0,1600/width,1600/height);
    canvas.width=Math.round(width*scale);
    canvas.height=Math.round(height*scale);
    ctx.setTransform(canvas.width/width,0,0,canvas.height/height,0,0);
    span=reduced.matches || failed ? 0 : Math.max(0,root.offsetHeight-height);
    if (!span && !playing) {
      cancelAnimationFrame(raf);
      raf=0;
      canvas.style.visibility='hidden';
      target=0;
      paint(0);
    }
    else if (playing) schedule();
    else sync();
  }
  function pause() {
    playing=false;
    target=progress;
    toggle.textContent='Play';
  }
  function play() {
    if (playing || failed) return;
    if (progress>=.99 || progress<.01) progress=0;
    playing=true;
    previous=0;
    toggle.textContent='Pause';
    schedule();
  }
  toggle.textContent="Play";
  watch.onclick=play;
  toggle.onclick=()=>playing?pause():play();
  controls.querySelector('.close').onclick=()=>{
    pause();
    document.querySelector('#your-game').scrollIntoView({behavior:'instant'});
    sync();
  };
  function interrupt() { if (playing) pause() }
  for (const type of ['wheel','touchstart','pointerdown']) {
    window.addEventListener(type,e=>{
      if (!controls.contains(e.target) && !watch.contains(e.target)) interrupt();
    },{passive:true});
  }
  window.addEventListener('keydown',e=>{
    if (['Escape','PageUp','PageDown','Home','End','ArrowUp','ArrowDown'].includes(e.key) ||
        (e.key===' ' && e.target===document.body)) interrupt();
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden) interrupt()});
  document.querySelectorAll('a[href^="#"]').forEach(a=>a.addEventListener('click',interrupt));
  window.addEventListener('scroll',sync,{passive:true});
  new ResizeObserver(layout).observe(stage);
  new IntersectionObserver(([entry])=>{if(!entry.isIntersecting) interrupt()}).observe(stage);
  reduced.addEventListener('change',()=>{pause();layout()});
  watch.hidden=false;
  layout();
})();
