(() => {
  'use strict';
  const root=document.querySelector('.round');
  const stage=root.querySelector('.stage');
  const canvas=stage.querySelector('canvas');
  canvas.hidden=true;
  const ctx=canvas.getContext('2d',{alpha:false});
  if (!ctx || !window.GolfRound) return;
  const {ease,render}=window.GolfRound;
  const intro=stage.querySelector('.intro'), shade=stage.querySelector('.cinema-shade');
  const toggle=stage.querySelector('.toggle'), bar=stage.querySelector('.timeline');
  const yardage=stage.querySelector('.yardage');
  const chapters=Array.from(stage.querySelectorAll('[data-window]'),el=>({
    el,times:el.dataset.window.split(',').map(Number),image:el.querySelector('img'),
    mobile:el.dataset.mobileEnter?.split(',').map(Number)
  }));
  const shots=Array.from(stage.querySelectorAll('[data-shot]'));
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const art={};
  let w,h,span,top,clock=0,goal=0,frame=0,previous=0,playing=false,enabled=false;
  let inView=true,bufferedFor=0;
  // Keep only a moving decode window, with a few landing frames for jumps.
  // A new seek replaces the queue, so fast scrolling never starts the whole film.
  function sequence(poster) {
    const ready=new Map([[0,poster]]), pending=new Set(), failed=new Set();
    const anchors=new Set([0,60,145,385,665,875,1005]);
    let target=-1, queue=[], direction=1;
    let last={index:0,image:poster};
    function pump() {
      while(!reduced.matches && pending.size<6 && queue.length) {
        const index=queue.shift();
        if(index<1 || index>1005 || ready.has(index) || pending.has(index) || failed.has(index)) continue;
        pending.add(index);
        const image=new Image();
        image.decoding='async';
        image.onerror=()=>{pending.delete(index);failed.add(index);pump()};
        image.onload=async()=>{
          if(image.decode) {
            try { await image.decode() } catch { image.onerror();return }
          }
          pending.delete(index);
          if(anchors.has(index) || Math.abs(target-index)<=16) {
            ready.set(index,image);
            if(!ready.has(target) || index===target) schedule();
          }
          pump();
        };
        image.src=window.GolfRound.source(index);
      }
    }
    return next=>{
      if(!reduced.matches && next!==target) {
        direction=next>target?1:-1;
        target=next;
        for(const i of ready.keys()) {
          if(!anchors.has(i) && Math.abs(target-i)>16) ready.delete(i);
        }
        queue=[target];
        for(let n=1;n<=16;n++) {
          queue.push(target+n*direction);
          if(n<=6) queue.push(target-n*direction);
        }
        if(next) queue.splice(5,0,...anchors);
        pump();
      }
      // Retain the last painted frame across a jump until a better one
      // arrives. Never flash the opening poster between two drone frames.
      let index=last.index;
      for(const i of ready.keys()) if(Math.abs(next-i)<Math.abs(next-index)) index=i;
      if(index!==last.index) last={index,image:ready.get(index)};
      return last;
    };
  }
  function paint(t) {
    const cam=render(ctx,w,h,t,art);
    const portrait=w/h<=.92;
    const fade=ease(.2,portrait?2.55:4.5,t);
    intro.style.opacity=1-fade;
    intro.style.translate='0 '+(-fade*36)+'px';
    intro.inert=fade>.96;
    stage.classList.toggle('in-play',t>2);
    let opacity=0;
    for(const {el,times:[a,b,c,d],image,mobile} of chapters) {
      const enter=portrait && mobile ? ease(mobile[0],mobile[1],t) : ease(a,b,t);
      const exit=ease(c,d,t),alpha=enter-exit;
      opacity=Math.max(alpha,opacity);
      el.style.visibility=alpha?'visible':'hidden';
      el.style.opacity=alpha;
      el.inert=alpha<.8;
      if(!alpha) continue;
      el.style.translate='0 '+((1-enter-exit)*h*.08)+'px';
      if(image) image.style.transform='perspective(1300px) rotateY('+(-19+enter*13+exit*22)+'deg) rotate('+(-3+enter*5+exit*4)+'deg)';
    }
    shade.style.opacity=Math.max(1-fade,opacity,.12);
    bar.style.transform='scaleX('+t/100+')';
    for (const [i,button] of shots.entries()) {
      if(i===cam.index) button.setAttribute('aria-current','step');
      else button.removeAttribute('aria-current');
    }
    const p=cam.focus,meters=Math.hypot(337-p.x,2018-p.y)/4;
    const label=t>=95.7?'Birdie':meters<7?Math.round(meters/.3048)+' ft':Math.round(meters/.9144)+' yds';
    if(yardage.textContent!==label) yardage.textContent=label;
    toggle.classList.toggle('replay',t>=99.95);
    toggle.setAttribute('aria-label',playing?'Pause round':t>=99.95?'Replay round':'Play round');
  }
  function schedule(){
    if(!frame && inView) frame=requestAnimationFrame(tick);
  }
  function play(on){
    playing=on;
    toggle.classList.toggle('playing',playing);
    schedule();
  }
  function seek(t) {
    goal=t;
    window.scrollTo({top:top+span*t/100,behavior:'instant'});
    schedule();
  }
  function tick(now) {
    frame=0;
    const dt=Math.min(50,previous?now-previous:16);
    previous=now;
    if(playing) {
      // Let automatic playback wait briefly for a delayed decode. Manual
      // scrolling always takes priority, including an immediate direction change.
      const wanted=window.GolfRound.sample(clock);
      const lag=Math.abs(art.sequence(wanted).index-wanted);
      if(lag>1 && bufferedFor<180) {
        bufferedFor+=dt;
        paint(clock);
        schedule();
        return;
      }
      if(lag<=1) bufferedFor=0;
      // Give the faster part of each swing a short slow-motion beat.
      const impact=[5,41.2,68.55,88.9].some(n=>Math.abs(n-clock)<1.1);
      clock=Math.min(100,clock+dt/(impact?640:406));
      seek(clock);
      if(clock>=100) play(false);
    } else {
      // Keep a single wheel notch from skipping contact on a short screen.
      // Large chapter jumps and deep links can still seek directly.
      const delta=(goal-clock)*(1-Math.exp(-dt/100));
      const limit=dt*(Math.abs(clock-5)<.85?.0035:.007);
      const nearTee=clock<12 && Math.abs(goal-clock)<6;
      clock+=nearTee?Math.max(-limit,Math.min(delta,limit)):delta;
      if(Math.abs(goal-clock)<.008) clock=goal;
      else schedule();
    }
    paint(clock);
  }
  function sync() {
    if(!enabled || playing) return;
    const raw=(scrollY-top)/span;
    goal=Math.max(0,Math.min(1,raw))*100;
    if(clock!==goal) schedule();
    if(raw<-.01 || raw>1.01) clock=goal;
  }
  function layout() {
    w=stage.clientWidth;h=stage.clientHeight;
    const ratio=Math.min(2,devicePixelRatio,Math.sqrt(3300000/(w*h)));
    canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
    ctx.setTransform(canvas.width/w,0,0,canvas.height/h,0,0);
    enabled=!reduced.matches;
    if(!enabled) play(false);
    root.classList.toggle('ready',enabled);
    root.style.height=enabled?h+Math.max(h,600)*9+'px':'';
    span=Math.max(1,root.offsetHeight-h);
    top=root.getBoundingClientRect().top+scrollY;
    goal=clock=enabled?Math.min(100,Math.max(0,(scrollY-top)/span*100)):0;
    paint(clock);
  }
  const load=name=>new Promise((resolve,reject)=>{
    const img=new Image();
    img.onload=()=>{art[name]=img;resolve()};
    img.onerror=reject;
    img.src='images/'+name+'.webp';
  });
  // Reserve the scroll distance before downloads finish, including for deep links.
  if(!reduced.matches) {
    const height=stage.clientHeight;
    root.style.height=height+Math.max(height,600)*9+'px';
  }
  load('address').then(()=>{
    art.sequence=sequence(art.address);
    layout();
    canvas.hidden=false;
    window.addEventListener('scroll',sync,{passive:true});
    new ResizeObserver(()=>{if(stage.clientWidth!==w||stage.clientHeight!==h) layout()}).observe(stage);
    new IntersectionObserver(([entry])=>{
      inView=entry.isIntersecting;
      if(!inView) play(false);
      else {sync();schedule()}
    }).observe(stage);
    reduced.addEventListener('change',layout);
    const stop=()=>{if(playing) play(false)};
    for(const type of ['wheel','touchmove']) window.addEventListener(type,stop,{passive:true});
    window.addEventListener('keydown',event=>{
      if(event.target!==toggle || !['Enter',' '].includes(event.key)) stop();
    });
    window.addEventListener('pointerdown',e=>{if(!toggle.contains(e.target))stop()});
    document.addEventListener('visibilitychange',()=>{ if(document.hidden)stop() });
    stage.querySelector('.watch').onclick=()=>play(true);
    stage.querySelector('.start').onclick=()=>play(true);
    toggle.onclick=()=>{
      if(clock>=99.95) {clock=0;seek(0)}
      play(!playing);
    };
    for(const button of shots) button.onclick=()=>{play(false);seek(Number(button.dataset.shot))};
    for(const link of document.querySelectorAll('a[href^="#"]')) link.addEventListener('click',stop);
  }).catch(()=>{
    root.style.height='';
    root.classList.remove('ready');
  });
})();
