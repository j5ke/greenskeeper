/* The shot clock is a position, never an accumulated simulation. Coordinates
   follow the surveyed 724 x 2172 course plate, four pixels per metre. */
(() => {
  'use strict';
  const { min, max, sin, PI, pow } = Math;
  const mix = (a,b,t) => a+(b-a)*t;
  const unit = t => min(1,max(0,t));
  const range = (a,b,t) => unit((t-a)/(b-a));
  const smooth = x => x*x*(3-2*x);
  const ease = (a,b,t) => smooth(range(a,b,t));
  const plays = [
    // Address, impact, rest, endpoint, apex (metres), lateral curve.
    [0,5,28,325,1090,31,-37],
    [36,41.2,57,377,1630,22,18],
    [64,68.55,79,337,1993.616,19,0],
    [85,88.9,95,337,2018,0,0.44]
  ];
  const origin = [0,0,0,360,53];
  function position(i,time) {
    const from = plays[i-1] || origin;
    const [,hit,end,x,y,apex,bend] = plays[i];
    // Match the time ramp in drone.path through the two iron finishes.
    const elapsed = range(hit,end,time);
    const dt=max(0,time-hit);
    let t=elapsed;
    if(i===1 || i===2) {
      const flight=elapsed*(.008+.992*ease(0,.37,elapsed));
      t=mix(.0011*(dt/1.4)**3,flight,ease(2.35,i===1?6:4.9,dt));
    } else if(i===3) t*=.045+.955*ease(0,.44,elapsed);
    const air = min(1,t/.82);
    let z = 4*apex*air*(1-air);
    if (t>.82) z = apex*.029*Math.abs(sin((t-.82)*PI/.09))*(1-range(.82,1,t));
    const u = i===3 ? 1.68*t-.68*t*t : t<.82 ? 1.31*t-.22*t*t : 1-(1-.82*(1.31-.22*.82))*pow((1-t)/.18,2);
    return {x:mix(from[3],x,u)+bend*sin(u*PI), y:mix(from[4],y,u),z,t};
  }

  // One clock, two frame rates. The first 145 samples are the original tee
  // camera. The rest are either drone, iron, wedge or putting cameras.
  const sample=t=>t<12?Math.min(144,Math.round(t*12)):Math.min(1005,25+Math.round(t*10));
  const source=index=>index<=144
    ? 'images/launch/'+String(index).padStart(3,'0')+'.webp'
    : 'images/round/'+String(index-25).padStart(4,'0')+'.webp';

  function camera(w,h,t) {
    const index=t<36?0:t<64?1:t<85?2:3;
    const [start,hit]=plays[index];
    const phase=range(start,hit,t)*.65+range(hit,hit+2.2,t)*.35;
    // Transcribe the lens shifts from the macro rigs. Cropping around the
    // subject preserves the club and the line of the putt in portrait.
    let anchor=.5;
    const iron=t>=39.9 && t<42.6, wedge=t>=67.3 && t<69.9;
    if(iron) anchor+=.105*(1-ease(39.9,41.2,t));
    else if(wedge) anchor+=.105*(1-ease(67.25,68.55,t));
    else if(t>=86.4) anchor+=.105*(1-ease(88.9,90.2,t));
    else {
      for(const [end,cut] of [[28,39.8],[57,67.2],[79,86.3]]) {
        if(t>=end-.6 && t<=cut) anchor+=.105*ease(end-.6,cut-1.6,t);
      }
      for(const [hit,finish] of [[41.2,47.1],[68.55,73.4]]) {
        if(t>=hit && t<finish) anchor+=.07*(1-ease(hit+2,finish,t));
      }
    }
    const width=max(w,h*16/9),height=width*9/16;
    // Project the rolling ball into the orbiting camera. On a narrow screen
    // the full-width crop would otherwise lose the ball halfway to the cup.
    if(t>=90.2 && t<95) {
      const v=ease(90.2,94.9,t),a=mix(.25,-1.26,v);
      const lift=sin(PI*v), d=44+68*lift-16*v, z=40+82*lift-7*v;
      const dx=min((2018-position(3,t).y)*12.5,16*pow(lift,.6));
      const dy=(position(3,t).x-337)*25*.18*v;
      const distance=Math.hypot(d,z);
      const depth=distance-((dx*sin(a)-dy*Math.cos(a))*d+1.22*v*z)/distance;
      anchor+=(dx*Math.cos(a)+dy*sin(a))*(40+9*v)/(36*depth);
    }
    const macro=iron||wedge||(t>=86.4&&t<90.2);
    const subject=macro?.45:.5;
    const x=min(0,max(w-width,mix(w*subject-width*anchor,(w-width)*anchor,ease(.62,1.5,w/h))));
    const y=(h-height)*.5;
    return {index,focus:position(index,t),phase,x,y,width,height};
  }
  // The optical centre follows the ball in the rendered sequence. Track
  // Blender's lens shift when cropping for different viewport shapes.
  function opening(c,w,h,frame) {
    const time=frame.index/12;
    const cx=.695-.16*ease(1,5,time)-.035*ease(5,7,time);
    const cy=.5+16/9*(-.047+.02*ease(1,5,time)-.103*ease(5.2,8.4,time)+.1*ease(9,12,time));
    const phone=w/h<=.92;
    const pull=phone?1-ease(1.45,5,time):0;
    const height=mix(max(w*9/16,h),max(w*9/16,min(w*1.08,h*.49)),pull);
    const width=height*16/9;
    const lead=ease(2,4.85,time)-ease(5.7,7.8,time);
    const x=phone?max(min(w*.5,width*.106+w*.055),w*(.5-.125*lead)):cx*w;
    const left=min(0,max(w-width,x-cx*width));
    const top=height<h?h-height:(h-height)*cy;
    c.drawImage(frame.image,left,top,width,height);
    if(top>0) {
      const blend=c.createLinearGradient(0,top,0,top+height*.22);
      blend.addColorStop(0,'#11251c');blend.addColorStop(1,'rgba(17,37,28,0)');
      c.save();c.globalAlpha=ease(0,.08,pull);
      c.fillStyle=blend;c.fillRect(0,0,w,top+height*.22);c.restore();
    }
  }

  function render(c,w,h,t,art) {
    const cam=camera(w,h,t);
    const frame=art.sequence?.(sample(t)) || {index:0,image:art.address};
    if(frame.index<=144) opening(c,w,h,frame);
    else {
      const lens=camera(w,h,(frame.index-25)/10);
      c.drawImage(frame.image,lens.x,lens.y,lens.width,lens.height);
    }
    return cam;
  }
  window.GolfRound={render,position,camera,plays,ease,sample,source};
})();
