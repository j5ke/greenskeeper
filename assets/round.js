/* The shot clock is a position, never an accumulated simulation. Coordinates
   follow the surveyed 724 x 2172 course plate, four pixels per metre. */
(() => {
  'use strict';
  const { min, max, sin, cos, PI, pow } = Math;
  const mix = (a,b,t) => a+(b-a)*t;
  const unit = t => min(1,max(0,t));
  const range = (a,b,t) => unit((t-a)/(b-a));
  const smooth = x => x*x*(3-2*x);
  const ease = (a,b,t) => smooth(range(a,b,t));
  const logMix = (a,b,t) => a*pow(b/a,t);
  const plays = [
    // Address, impact, rest, endpoint, apex (metres), lateral curve.
    [0,5,28,325,1090,31,-37],
    [36,41.2,57,377,1630,22,18],
    [64,68.55,79,337,1993.616,19,-6],
    [85,88.9,95,337,2018,0,1.35]
  ];
  const origin = [0,0,0,360,53];
  function position(i,time) {
    const from = plays[i-1] || origin;
    const [,hit,end,x,y,apex,bend] = plays[i];
    // Stretch the first few metres after an iron strike for the follow-through.
    const elapsed = range(hit,end,time);
    const t = i===1 || i===2 ? elapsed*(.008+.992*ease(0,.37,elapsed)) : elapsed;
    const air = min(1,t/.82);
    let z = 4*apex*air*(1-air);
    if (t>.82) z = apex*.029*Math.abs(sin((t-.82)*PI/.09))*(1-range(.82,1,t));
    const u = i===3 ? 1.68*t-.68*t*t : t<.82 ? 1.31*t-.22*t*t : 1-(1-.82*(1.31-.22*.82))*pow((1-t)/.18,2);
    return {x:mix(from[3],x,u)+bend*sin(u*PI), y:mix(from[4],y,u),z,t};
  }

  function camera(w,h,time) {
    const narrow = w/h<.92;
    const wide = max(w/708,h/1150);
    const close = min(h/17,w/15);
    // Anchor each lens change to a stationary lie, then follow the next shot.
    const index = time<36 ? 0 : time<64 ? 1 : time<85 ? 2 : 3;
    const focus = position(index,time);
    const phase = range(plays[index][0],plays[index][1],time)*.65+
                  range(plays[index][1],plays[index][1]+2.2,time)*.35;
    const a = ease(28,36,time), b = ease(40.7,46.9,time), d = ease(57,64,time);
    const e = ease(68,73.7,time), f = ease(79,85,time);
    let scale = logMix(wide*2.25,wide,ease(10,23,time));
    scale = logMix(scale,close,a);
    scale = logMix(scale,wide*1.23,b);
    scale = logMix(scale,close,d);
    scale = logMix(scale,max(wide*1.21,h/480),e);
    // Track the rolling ball and the hole together. Interpolating altitude
    // instead of focal length avoids a screen-space reversal on the putt.
    const address=min(h/40.64,w/23);
    const magnification=min(h/4,w/4)/address;
    const remaining=index===3 ? unit((2018-focus.y)/24.384) : 1;
    const g=(1-remaining)/(1+remaining*(magnification-1));
    scale = logMix(scale,address,f)*(1+(magnification-1)*g);
    const roll = -.35*(1-ease(10,23,time))+.10*a-.17*b+.17*d-.1*e;
    const height = .47+.10*ease(11,24,time)-.09*a+.10*b-.10*d+.07*e-.35*f+.30*g
                  -.075*ease(71,74,time)*(1-ease(75,78,time));
    const centerX = w*(.5-.075*(a-b+d-e)+.055*ease(94,98,time));
    const centerY = h*(height+(narrow?.09*(1-f):0));
    // Shift the camera ahead during the putt to keep the cup inside the frame.
    const x = mix(360,focus.x,ease(wide,wide*1.85,scale));
    const y = min(2172-((h-centerY)*cos(roll)+w*.58*Math.abs(sin(roll)))/scale,
                  max(focus.y,(centerY*cos(roll)+w*.58*Math.abs(sin(roll)))/scale));
    function project(p) {
      const dx = (p.x-x)*scale, dy = (p.y-y)*scale;
      return {x:centerX+dx*cos(roll)-dy*sin(roll),
              y:centerY+dx*sin(roll)+dy*cos(roll)};
    }
    return {index,phase,scale,roll,focus,project,centerX,centerY,x,y};
  }

  function oval(c,x,y,rx,ry,fill,angle=0) {
    c.beginPath();c.ellipse(x,y,rx,ry,angle,0,2*PI);c.fillStyle=fill;c.fill();
  }
  function glow(c,x,y,r,color) {
    const grad=c.createRadialGradient(x,y,0,x,y,r);
    grad.addColorStop(0,color);grad.addColorStop(1,'rgba(255,218,135,0)');
    c.fillStyle=grad;c.fillRect(x-r,y-r,2*r,2*r);
  }
  // The optical centre follows the ball in the rendered sequence. Track
  // Blender's lens shift when cropping for different viewport shapes.
  function opening(c,w,h,t,art) {
    const frame=art.launch?.(t) || {image:art.address,index:0};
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
    return {x:left+width*cx,y:top+height*cy,radius:width*.0075,rotation:0};
  }

  function terrain(c,w,h,t,art,cam) {
    const {scale:s,x,y,centerX,centerY,roll}=cam;
    c.save();
    c.translate(centerX,centerY);c.rotate(roll);c.scale(s,s);c.translate(-x,-y);
    // Mirror the distant edge outside the crop during banked turns.
    c.drawImage(art.hole,0,0,724,2172);
    if(x*s<w*.65 || (724-x)*s<w*.65) {
      c.save();c.scale(-1,1);
      c.drawImage(art.hole,0,0,724,2172);c.drawImage(art.hole,-1448,0,724,2172);
      c.restore();
    }
    // Georeferenced fine grass restores detail as the drone drops to player height.
    const detail=ease(2.7,10,s);
    if(detail>0 && art.turf){
      c.save();c.globalAlpha*=detail*.8;
      // The two texture frequencies stay locked to the same point on the green.
      function grass(tile) {
        const right=(w*.62+h*.1)/s, down=(h*.83+w*.1)/s;
        const firstX=Math.floor((x-right-337)/tile+.5),lastX=Math.ceil((x+right-337)/tile+.5);
        const firstY=Math.floor((y-down-2018)/tile+.5),lastY=Math.ceil((y+down-2018)/tile+.5);
        for(let j=firstY;j<lastY;j++)for(let i=firstX;i<lastX;i++){
          c.save();c.translate(337+i*tile,2018+j*tile);c.scale(i%2?-1:1,j%2?-1:1);
          c.drawImage(art.turf,-tile*.5,-tile*.5,tile+.45/s,tile+.45/s);
          c.restore();
        }
      }
      const fine=ease(34,115,s);
      if(fine<1) grass(48);
      if(fine>0) {c.save();c.globalAlpha*=fine;grass(9);c.restore()}
      const green=ease(75,80,t);
      c.fillStyle='rgba('+[10+green*45,63+green*30,28+green*8,.42+green*.2].join(',')+')';
      c.fillRect(x-800,y-800,1600,1600);c.restore();
    }
    if(t>54){
      const r=max(.216,3/s);
      const rim=c.createLinearGradient(337-r,2018-r,337+r,2018+r);
      rim.addColorStop(0,'#22350b');rim.addColorStop(.6,'#617138');rim.addColorStop(1,'#c5c267');
      oval(c,337,2018,r*1.08,r*1.08,rim);
      const inside=c.createRadialGradient(337-r*.18,2018-r*.2,r*.38,337,2018,r);
      inside.addColorStop(0,'#050805');inside.addColorStop(.78,'#15170e');
      inside.addColorStop(.84,'#74715e');inside.addColorStop(.90,'#b7b49c');inside.addColorStop(.96,'#473820');inside.addColorStop(1,'#382616');
      oval(c,337,2018,r,r,inside);
      if(s>40) {
        for(let k=0;k<130;k++){
          const u=k*2.4;
          oval(c,337+cos(u)*r*1.04,2018+sin(u)*r*1.04,.003,.009+.007*sin(k),k%3?'#475722':'#91a54b',u);
        }
      }
      if(t>83 && t<89.5){
        c.save();
        c.globalAlpha*=ease(83,85,t)*(1-ease(88,89.5,t));
        for(let j=1;j<28;j++) {
          const u=j/28;
          const diameter=max(.04,1/s);
          oval(c,337+1.35*sin(PI*u),1993.616+24.384*u,diameter,diameter,'rgba(255,255,218,.62)');
        }
        c.restore();
      }
      if(t<84){
        c.save();c.globalAlpha=1-ease(81,84,t);
        c.translate(337,2018);
        c.strokeStyle='rgba(0,18,2,.48)';c.lineWidth=max(.1,1.4/s);
        c.beginPath();c.moveTo(0,0);c.lineTo(8,11);c.stroke();
        c.fillStyle='#fff';c.fillRect(-.11,0,.22,5.2);
        c.fillStyle='#e54123';c.beginPath();c.moveTo(0,5);c.quadraticCurveTo(1.4,4.9,3.6,6.1+.45*sin(t*1.35));
        c.quadraticCurveTo(1.4,6.4,0,7.6);c.fill();
        c.restore();
      }
    }
    if(t>29){
      const player = t<59 ? 1 : t<81 ? 2 : 3;
      const lie=plays[player-1];
      const reveal=ease(lie[2]+1,lie[2]+5,t)*(1-ease(plays[player][1]+2,plays[player][1]+5,t));
      if(reveal>0) {
        c.save();c.globalAlpha=reveal;
        window.drawGolfer(c,lie[3],lie[4],4,player===cam.index?cam.phase:0,player===3);
        c.restore();
      }
    }
    c.restore();
  }

  function flight(c,w,h,time,cam) {
    const {focus:p,scale:s,index:i,project}=cam;
    const ground=project(p);
    const lift=min(h*.115,p.z*4*s*.38);
    const radius=max(min(w,h)*.0065,.0854*s)*(1+p.z*.038);
    const lateral=i===1?.065:.35;
    const ball={x:ground.x-lift*lateral,y:ground.y-lift,radius,rotation:.08*sin(p.t*22)};
    const offset=min(p.z*3*s,h*.23);
    if(time<95) oval(c,ground.x+offset*.65+radius*.46,ground.y+offset+radius*.56,
         radius*1.18,radius*.91,'rgba(4,20,0,'+(.54/(1+p.z*.21))+')',.4);
    const [,hit,end]=plays[i];
    if(time>hit && time<end+3 && i!==3) {
      const past = min(time-hit,8);
      c.save();c.globalAlpha*=1-ease(end-.7,end+3,time);c.lineCap='round';
      let last=ball;
      for(let k=1;k<=65;k++){
        const point=position(i,time-past*k/65);
        const v=project(point), z=min(h*.115,point.z*4*s*.38);
        v.x-=z*lateral;v.y-=z;
        c.strokeStyle='rgba(255,246,177,'+(.88*(1-k/66))+')';
        c.lineWidth=(1-k/70)*max(3,h*.005);
        c.beginPath();c.moveTo(last.x,last.y);c.lineTo(v.x,v.y);c.stroke();last=v;
      }
      c.restore();
    }
    if(i!==3 && p.t>=.82 && time<=end+2) {
      const ripple=range(.82,1.1,(time-hit)/(end-hit));
      c.strokeStyle='rgba(255,255,220,'+(.75*(1-ripple))+')';c.lineWidth=1.6;
      c.beginPath();c.arc(ground.x,ground.y,8+ripple*40,0,2*PI);c.stroke();
    }
    return ball;
  }

  function render(c,w,h,t,art) {
    const turn=ease(11.45,12.55,t);
    const cam=camera(w,h,t);
    let ball;
    if(turn<1) ball=opening(c,w,h,min(12,t),art);
    else ball={x:w*.5,y:h*.447,radius:max(w,h*16/9)*.0075,rotation:0};
    if(turn>0) {
      c.save();c.globalAlpha=turn;terrain(c,w,h,t,art,cam);c.restore();
      c.save();c.globalAlpha=ease(14,16,t);
      const overhead=flight(c,w,h,t,cam);c.restore();
      const follow=ease(12,14,t);
      for(const key in ball) ball[key]=mix(ball[key],overhead[key],follow);
    }
    if(t>10 && t<14) {
      const flash=sin((t-10)*PI/4)**3;
      glow(c,ball.x,ball.y,max(w,h)*.83,'rgba(255,223,159,'+(.95*flash)+')');
      glow(c,ball.x,ball.y,h*.23,'rgba(255,252,233,'+flash+')');
    }
    if(t>=12 && t<96){
      const drop=ease(95,96,t);
      const r=ball.radius*(1-.53*drop);
      c.save();c.translate(ball.x,ball.y+drop*ball.radius*.48);
      c.rotate(ball.rotation);c.globalAlpha=turn*(1-drop);
      c.drawImage(art.ball,-r,-r,2*r,2*r);c.restore();
    }
    return cam;
  }
  window.GolfRound={render,position,camera,plays,ease};
})();
