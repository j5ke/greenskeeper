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
  const quality=stage.querySelector('.quality');
  const status=stage.querySelector('.film-status');
  const dataSaver=matchMedia('(prefers-reduced-data: reduce)');
  const connection=window.navigator?.connection;
  const last=299, perSheet=6;
  let top=0, span=0, progress=0, target=0, playing=false, raf=0, failed=false;
  let width=0, height=0, portrait=false, previous=0, direction=1;
  let slow=false, slowRequests=0, waitingSince=0, visible=true;
  let avc=!!(window.VideoDecoder && window.EncodedVideoChunk && location.protocol!=='file:');
  const sheets=new Map();
  const pending=new Map();
  let wanted=[];
  let loadedScreens=false;
  function loadScreens() {
    if (loadedScreens) return;
    for (const img of screens) img.src=img.dataset.src;
    loadedScreens=true;
  }
  const auto=()=>quality.value==='auto';
  const conserve=()=>dataSaver.matches || connection?.saveData ||
    ['slow-2g','2g'].includes(connection?.effectiveType);
  const lite=()=>quality.value==='lite' || (auto() && (slow || conserve()));
  const pinned=()=>!failed && quality.value!=='off' && !reduced.matches && !(auto() && conserve());

  function schedule() {
    if (!raf && !failed && visible && (span || playing)) raf=requestAnimationFrame(tick);
  }

  // Each group is a closed GOP. Decode it forward once, then read the frames
  // in either direction without asking the browser to seek a video.
  async function decodeGroup(data,w,h) {
    const view=new DataView(data);
    const frames=[];
    const decoder=new VideoDecoder({
      output:frame=>frames.push(frame),
      error:()=>{} // A decoder error also rejects flush().
    });
    try {
      decoder.configure({codec:'avc1.640020',codedWidth:w,codedHeight:h});
      let pos=4*perSheet;
      for (let i=0;i<perSheet;i++) {
        const size=view.getUint32(i*4);
        decoder.decode(new EncodedVideoChunk({
          type:i?'delta':'key',timestamp:Math.round(i*1e6/30),data:new Uint8Array(data,pos,size)
        }));
        pos+=size;
      }
      await decoder.flush();
      if (frames.length!==perSheet) throw Error('Incomplete group');
      return {frames,w,h,close:()=>frames.forEach(f=>f.close())};
    } catch (err) {
      frames.forEach(f=>f.close());
      throw err;
    } finally {
      if (decoder.state!=='closed') decoder.close();
    }
  }

  function clearBuffer() {
    wanted=[];
    for (const task of pending.values()) task.abort();
    pending.clear();
    for (const sheet of sheets.values()) sheet.close();
    sheets.clear();
    waitingSince=0;
  }
  function downgrade() {
    slow=true;
    status.textContent='Using the lightweight animation for this connection.';
    // Keep the displayed frame while loading its replacement.
    clearBuffer();
    schedule();
  }

  async function load(id,task) {
    const compact=lite();
    const video=avc && !compact;
    const [w,h]=portrait ? (compact?[360,720]:[640,1280]) : (compact?[640,360]:[1280,720]);
    const ext=compact?'.webp':video?'.bin':'-hd.webp';
    const url='images/flight/'+(portrait?'portrait':'wide')+'/'+String(id).padStart(2,'0')+ext;
    const canFetch=location.protocol!=='file:' && (video || window.createImageBitmap);
    if (!canFetch) {
      const image=new Image();
      image.decoding='async';
      image.src=url;
      await image.decode();
      return {image,w,h,close(){}};
    }
    const start=performance.now();
    const response=await fetch(url,{signal:task.signal});
    if (!response.ok) throw Error('Missing film group');
    const body=video ? await response.arrayBuffer() : await response.blob();
    if (task.signal.aborted) return;
    // Safari need not expose a connection estimate. Measure real transfers.
    // Two slow groups or a single long stall are enough to switch tiers.
    if (auto() && !compact) {
      const elapsed=performance.now()-start;
      slowRequests=elapsed>280 ? slowRequests+1 : 0;
      if (slowRequests>=2 || elapsed>650) {downgrade();return}
    }
    if (video) {
      try {return await decodeGroup(body,w,h)}
      catch (err) {
        if (task.signal.aborted) return;
        avc=false;
        return load(id,task);
      }
    }
    const image=await createImageBitmap(body);
    return {image,w,h,close:()=>image.close()};
  }

  function pump() {
    for (const id of wanted) {
      if (pending.size>=2 || failed) break;
      if (pending.has(id) || sheets.has(id)) continue;
      const task=new AbortController();
      pending.set(id,task);
      const timer=setTimeout(()=>{
        if (task.signal.aborted) return;
        if (auto() && !lite()) downgrade();
        else task.abort();
      },auto() && !lite()?950:6000);
      load(id,task).then(sheet=>{
        if (!sheet) return;
        if (pending.get(id)!==task || !wanted.includes(id)) sheet.close();
        else sheets.set(id,sheet);
      }).catch(()=>{
        if (pending.get(id)!==task || !wanted.includes(id)) return;
        if (!lite()) {
          quality.value='auto';
          downgrade();
        } else {
          failed=true;
          clearBuffer();
          pause();
          status.textContent='Animation unavailable. You can still explore the app.';
          layout();
        }
      }).finally(()=>{
        clearTimeout(timer);
        if (pending.get(id)===task) {
          pending.delete(id);
          schedule();
          pump();
        }
      });
    }
  }

  function buffer(frame,goal) {
    const id=Math.floor(frame/perSheet), dest=Math.floor(goal/perSheet);
    const d=direction;
    const limit=lite() || avc ? 4 : 3;
    wanted=[...new Set([id,id+d,dest,id-d,id+2*d,id-2*d])]
      .filter(i=>i>=0 && i<50).slice(0,limit);
    for (const [key,task] of pending) if (!wanted.includes(key)) {
      pending.delete(key);
      task.abort();
    }
    for (const [key,sheet] of sheets) if (!wanted.includes(key)) {
      sheet.close();
      sheets.delete(key);
    }
    pump();
  }

  function draw(frame,alpha) {
    const sheet=sheets.get(Math.floor(frame/perSheet));
    if (!sheet) return;
    const {w,h}=sheet;
    const scale=Math.max(width/w,height/h);
    const dw=w*scale, dh=h*scale;
    const t=frame*1.6;
    const x=(width-dw)*(portrait ? .5 : .695-.195*ease(0,40,t));
    const y=portrait?(height-dh)*.5+height*.27*(1-ease(0,32,t)):
      (height-dh)*(.416+.084*ease(0,35,t));
    const local=frame%perSheet;
    ctx.globalAlpha=alpha;
    if (sheet.frames) ctx.drawImage(sheet.frames[local],0,0,w,h,x,y,dw,dh);
    else ctx.drawImage(sheet.image,(local%3)*w,Math.floor(local/3)*h,w,h,x,y,dw,dh);
  }
  // Pulse once where each flight lands. The marks shrink back into the
  // tracked ball before it leaves, in either direction of travel.
  function landing(frame) {
    for (const hit of [106,152,195]) {
      const u=clamp((frame-hit+4)/9);
      if (!u || u===1) continue;
      // Screen-space offsets in the 960x540 master. On the approach
      // the camera leads the ball so the cup stays in view.
      const scale=portrait ? Math.max(width/480,height/960) : Math.max(width/960,height/540);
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
    const frame=sample*.8;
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
    if (!visible || document.hidden || (!span && !playing)) return;
    if (playing) target=Math.min(1,progress+dt/10000);
    const diff=target-progress;
    if (diff) direction=Math.sign(diff);
    let p=playing || Math.abs(diff)<.00015?target:progress+diff*(1-Math.exp(-dt/78));
    // Ease wheel and Page Down steps too. Only seek directly for a jump
    // across most of the film or when a slow request has already stalled us.
    if (!playing && (Math.abs(diff)>.48 || (waitingSince && now-waitingSince>100))) p=target;
    const sample=p*last;
    if (!p && !playing) {
      canvas.style.visibility='hidden';
      paint(0);
      previous=0;
      clearBuffer();
      return;
    }
    if (sample>34 && sample<252) loadScreens();
    buffer(sample,target*last);
    if (!sheets.has(Math.floor(sample/perSheet))) {
      if (!waitingSince) waitingSince=now;
      previous=0;
      return; // the decode callback wakes this loop
    }
    waitingSince=0;
    renderSample(sample);
    paint(p);
    if (playing) {
      if (span) window.scrollTo({top:top+p*span,behavior:'instant'});
      if (p===1) pause();
    }
    if (playing || p!==target) schedule();
    else previous=0;
  }
  function renderSample(sample) {
    const base=Math.floor(sample);
    if (portrait && sample<22) {
      ctx.globalAlpha=1;
      ctx.fillStyle='#0c1c13';
      ctx.fillRect(0,0,width,height);
    }
    canvas.style.visibility='visible';
    draw(base,1);
    if (sample>base) draw(base+1,sample-base);
    if (portrait && sample<25) {
      const edge=height*.27*(1-ease(0,32,base*1.6));
      const feather=ctx.createLinearGradient(0,edge+1,0,edge+height*.23);
      feather.addColorStop(0,'#0c1c13');
      feather.addColorStop(1,'rgba(12,28,19,0)');
      ctx.globalAlpha=1-ease(32,40,sample*1.6);
      ctx.fillStyle=feather;
      ctx.fillRect(0,0,width,edge+height*.23);
      ctx.globalAlpha=1;
    }
    landing(sample*.8);
  }
  function sync(event) {
    if (playing || !span || failed) return;
    const next=clamp((scrollY-top)/span);
    if (scrollY>=top+span+height || scrollY+height<=top) return;
    if (event && next===progress && next===target) return;
    target=next;
    schedule();
  }
  function layout() {
    const before=portrait;
    root.classList.toggle('scrub',pinned());
    top=root.getBoundingClientRect().top+scrollY;
    height=stage.offsetHeight;
    width=stage.offsetWidth;
    portrait=width/height<=.92;
    if (before!==portrait) clearBuffer();
    const scale=Math.min(window.devicePixelRatio||1,1280/width,1280/height);
    const w=Math.round(width*scale),h=Math.round(height*scale);
    if (canvas.width!==w || canvas.height!==h) {
      canvas.width=w;
      canvas.height=h;
      canvas.style.visibility='hidden';
    }
    ctx.setTransform(w/width,0,0,h/height,0,0);
    // ResizeObserver fires before paint. Restore the current frame immediately
    // so collapsing mobile browser chrome never reveals the opening poster.
    if (progress && sheets.has(Math.floor(progress*last/perSheet))) {
      renderSample(progress*last);
      paint(progress);
    }
    span=pinned()?Math.max(0,root.offsetHeight-height):0;
    watch.hidden=failed || quality.value==='off';
    if (!span && !playing) {
      cancelAnimationFrame(raf);
      raf=0;
      clearBuffer();
      canvas.style.visibility='hidden';
      target=0;
      paint(0);
    } else if (playing) schedule();
    else sync();
  }
  function pause() {
    playing=false;
    target=progress;
    toggle.textContent='Play';
  }
  function play() {
    if (playing || failed || quality.value==='off') return;
    if (progress>=.99 || progress<.01) progress=0;
    playing=true;
    previous=0;
    toggle.textContent='Pause';
    schedule();
  }
  toggle.textContent="Play";
  watch.onclick=play;
  toggle.onclick=()=>playing?pause():play();
  function skip() {
    pause();
    const destination=document.querySelector('#your-game');
    destination.focus({preventScroll:true});
    destination.scrollIntoView({behavior:'instant'});
    sync();
  }
  controls.querySelector('.close').onclick=skip;
  stage.querySelector('.explore').onclick=event=>{
    if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
    event.preventDefault();
    skip();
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
  document.addEventListener('visibilitychange',()=>{
    if (document.hidden) {interrupt();clearBuffer()}
    else sync();
  });
  document.querySelectorAll('a[href^="#"]').forEach(a=>a.addEventListener('click',interrupt));
  window.addEventListener('scroll',sync,{passive:true});
  new ResizeObserver(layout).observe(stage);
  new IntersectionObserver(([entry])=>{
    visible=entry.isIntersecting;
    if (!visible) {interrupt();clearBuffer()}
    else sync();
  }).observe(stage);
  function preferences() {
    const inTour=span && scrollY>=top && scrollY<=top+span;
    pause();
    clearBuffer();
    slow=false;
    slowRequests=0;
    status.textContent='';
    layout();
    if (inTour && !span) window.scrollTo({top,behavior:'instant'});
  }
  quality.hidden=false;
  quality.onchange=preferences;
  reduced.addEventListener('change',preferences);
  dataSaver.addEventListener('change',preferences);
  let saving=conserve();
  connection?.addEventListener?.('change',()=>{
    if (auto() && saving!==conserve()) preferences();
    saving=conserve();
  });
  layout();
})();
