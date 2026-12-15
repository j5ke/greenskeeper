/* Overhead golfer. All joints and club lengths are in metres, with the ball at
   the origin. Sample each pose from scratch so reverse scrubbing is lossless. */
(() => {
  'use strict';
  const {sin, cos, hypot, PI} = Math;
  const add = (p, v, s = 1) => [p[0]+v[0]*s,p[1]+v[1]*s,p[2]+v[2]*s];
  const delta = (p, q) => add(p, q, -1);
  const mix = (a,b,t) => add(a,delta(b,a),t);
  const unit = p => p.map(x => x/(hypot(...p)||1));
  const facing = a => [-cos(a),-sin(a),0];
  const lateral = a => [-sin(a),cos(a),0];
  const up = [0,0,1];

  // Time, grip centre, club direction, shoulder / hip / head turn, weight shift.
  // The head stays down through contact, then follows the shot.
  const swing = [
    [0,   .55, .03,.80, -.55,-.03,-.80, .03, 0, 0,0],
    [.12, .56,-.21,.84, -.46,-.62,-.59, .40,.15, .03,-.025],
    [.21, .57,-.42,1.04,-.07,-.99,-.10, .85,.33, .07,-.05],
    [.30, .64,-.55,1.36, .16,-.54, .84,1.24,.55, .10,-.06],
    [.40, .77,-.56,1.64, .08, .92, .38,1.50,.73, .14,-.06],
    [.46, .75,-.55,1.60, .04, .73, .68,1.35,.40, .12,-.02],
    [.54, .65,-.45,1.25,-.31,-.42, .85, .80,-.04,.06,.04],
    [.60, .54,-.20, .96,-.24,-.97, .02, .20,-.42,.02,.08],
    [.65, .55, .10, .80,-.55,-.10,-.80,-.14,-.60,0, .10],
    [.70, .51, .37, .89,-.38, .88,-.32,-.60,-.89,-.20,.13],
    [.76, .58, .62,1.19,-.10, .87, .49,-.98,-1.10,-.62,.16],
    [.83, .79, .74,1.55, .55, .22, .80,-1.40,-1.28,-1.2,.19],
    [.94,1.18, .48,1.79, .41,-.86,-.32,-1.94,-1.50,-1.55,.22],
    [1,  1.20, .45,1.76, .35,-.83,-.44,-1.97,-1.48,-1.58,.22]
  ];
  function sample(t) {
    const i = Math.max(1, swing.findIndex(k => k[0]>=t));
    const a=swing[i-1], b=swing[i], l=swing[i-2]||a, r=swing[i+1]||b;
    const dt=b[0]-a[0], u=(t-a[0])/dt;
    return a.map((x,j) => x+(b[j]-x)*u*u*(3-2*u)+u*(1-u)*dt*(
      (1-u)*(b[j]-l[j])/(b[0]-l[0])-u*(r[j]-x)/(r[0]-a[0])
    ));
  }

  function pose(t,putt) {
    let [,x,y,z,dx,dy,dz,turn,spin,look,shift] = sample(t);
    if (putt) {
      const a = t < .4 ? -.26*sin(t/.4*PI/2)**2 :
        t < .65 ? -.26*cos((t-.4)*PI*2) : .364*sin((t-.65)*PI/ .7);
      x=.30; y=.04+.59*sin(a); z=1.43-.59*cos(a);
      dx=-.30; dy=-.04+.84*sin(a); dz=-.84*cos(a);
      turn=-a*.22; spin=0; look=-Math.max(0,t-.75)*2; shift=0;
    }
    const rise=putt ? 0 : Math.max(0,Math.min(1,(t-.66)/.26));
    const footX=putt ? .735:1.03;
    const hip=[footX+.04,shift,.91+.09*rise];
    const chest=[footX-(putt ? .225:.19)+rise*.09,shift,1.34+.13*rise];
    const neck=add(add(chest,facing(look),.08),up,.09);
    const head=add(add(neck,facing(look),.115),up,.105);
    const hands=[x,y,z], shaft=unit([dx,dy,dz]);
    const club=add(hands,shaft,putt ? hypot(.30,.04,.84) : hypot(.55,.1,.8));
    // The striking face, not the centre of the putter, meets the ball.
    if(putt) club[1]-=.037;
    const feet=[], arms=[];
    for(const side of [-1,1]) {
      const lead=side===1;
      const pivot=lead?0:rise;
      const angle=lead?-.2:-pivot*1.50;
      const toe=[footX-.17,side*(putt ? .238:.265),.048];
      const ankle=add(toe,facing(angle),-.17+.105*pivot);
      ankle[2]=.103+.12*pivot;
      const socket=add(hip,lateral(spin),.113*side);
      const knee=add(mix(ankle,socket,.51),facing(spin*.55),.130-.1*rise);
      feet.push({toe,ankle,socket,knee,angle,pivot});

      const shoulder=add(chest,lateral(turn),.19*side);
      shoulder[2]+=(putt?dy*.18:-.085*sin(turn)+.03)*side;
      const hand=add(hands,shaft,lead ? -.045 : .045);
      // Two-bone IK. Bend in the plane pointing out from the ribcage.
      const d=delta(hand,shoulder), axis=unit(d);
      const bend=add(add(lateral(turn),up,-1.4*side),facing(turn),-.58*side);
      const pole=unit(add(bend,axis,-bend.reduce((n,v,i)=>n+v*axis[i],0)));
      const elbow=add(mix(shoulder,hand,.49),pole,side*Math.sqrt(Math.max(.002,.326**2-(hypot(...d)/2)**2)));
      arms.push({lead,shoulder,elbow,hand});
    }
    return {feet,arms,hip,chest,neck,head,hands,shaft,club,turn,look};
  }

  // Project the same geometry onto the turf for a coherent moving shadow.
  function shadow(c,p) {
    function shape(a,b,r,s=r) {
      const x=a[0]+a[2]*.95, y=a[1]+a[2]*.58;
      const X=b[0]+b[2]*.95, Y=b[1]+b[2]*.58;
      const u=Math.atan2(Y-y,X-x);
      c.moveTo(x+r*sin(u),y-r*cos(u));
      c.arc(X,Y,s,u-PI/2,u+PI/2);
      c.arc(x,y,r,u+PI/2,u+PI*1.5);
      c.closePath();
    }
    c.beginPath();
    for (const f of p.feet) {
      shape(f.toe,f.ankle,.055);
      shape(f.ankle,f.knee,.062,.082);
      shape(f.knee,f.socket,.08,.10);
    }
    shape(p.hip,p.chest,.17,.21);
    shape(p.chest,p.head,.105,.123);
    for (const a of p.arms) {
      shape(a.shoulder,a.elbow,.086,.045);
      shape(a.elbow,a.hand,.052,.037);
    }
    shape(p.hands,p.club,.012,.006);
    shape(p.club,p.club,.045);
    c.fillStyle='rgba(8,24,11,.37)';
    c.fill();
  }

  window.drawGolfer = function(c,x,y,scale,phase,putting=false) {
    const t=Math.max(0,Math.min(1,phase));
    const p=pose(t,putting);
    c.save();
    c.translate(x,y);
    c.scale(scale,scale);
    shadow(c,p);

    const skin=['#f0bf91','#ce875b','#9f5635','#62321e'];
    const navy=['#3d596e','#233f54','#172f42','#0f2534'];
    const khaki=['#f5e2bf','#d3bb92','#ac8964','#705943'];
    const ivory=['#fffef7','#f2f1e9','#c9ccca','#919694'];
    const metal=['#fff','#b4c0c8','#596469','#283139'];
    function paint(colors,x,y,r) {
      if(typeof colors==='string') return colors;
      const g=c.createRadialGradient(x-.38*r,y-.43*r,0,x,y,1.05*r);
      colors.forEach((color,i)=>g.addColorStop([0,.52,.85,1][i],color));
      return g;
    }
    function oval(a,w,h,angle,colors) {
      c.beginPath();
      c.ellipse(a[0],a[1],w,h,angle,0,PI*2);
      c.fillStyle=paint(colors,a[0],a[1],Math.max(w,h));
      c.fill();
    }
    function tube(a,b,r,s,colors) {
      const dx=b[0]-a[0],dy=b[1]-a[1],u=Math.atan2(dy,dx);
      const nx=sin(u),ny=-cos(u);
      c.beginPath();
      c.arc(a[0],a[1],r,u+PI/2,u+PI*1.5);
      c.arc(b[0],b[1],s,u-PI/2,u+PI/2);
      c.closePath();
      if(typeof colors==='string') c.fillStyle=colors;
      else {
        const w=Math.max(r,s)*(nx+ny>0?-1:1);
        const g=c.createLinearGradient(a[0]+w*nx,a[1]+w*ny,a[0]-w*nx,a[1]-w*ny);
        colors.forEach((color,i)=>g.addColorStop([0,.32,.72,1][i],color));
        c.fillStyle=g;
      }
      c.fill();
    }
    function line(a,b,r,color) {tube(a,b,r,r,color)}
    for (const {toe,ankle,socket,knee,angle,pivot} of p.feet) {
      const heel=add(ankle,facing(angle),-.046);
      tube(toe,heel,.074,.060,'#16292080');
      tube(toe,heel,.062,.053,ivory);
      line(add(toe,facing(angle),-.038),ankle,.022,'#9ca9a8');
      for(let i=1;i<5;i++) {
        const a=mix(toe,ankle,i*.14+.17);
        line(add(a,lateral(angle),-.021),add(a,lateral(angle),.021),.0045,'#faf9ef');
      }
      if(pivot>.2) oval(heel,.04*pivot,.049,angle,'#5d5443');
      tube(ankle,knee,.060,.082,khaki);
      tube(knee,socket,.087,.105,khaki);
      const crease=mix(knee,socket,.22);
      line(add(knee,up,.01),crease,.006,'#91765a66');
    }
    const {hip,chest,neck,head,hands,club,shaft,turn,look}=p;
    const [trail,lead]=p.arms;
    oval(hip,.134,.18,turn*.55,khaki);
    oval(mix(hip,chest,.10),.136,.177,turn*.55,'#4c3526');
    tube(mix(hip,chest,.22),chest,.158,.167,navy);
    tube(trail.shoulder,lead.shoulder,.083,.086,navy);
    for(const a of p.arms) {
      const cuff=mix(a.shoulder,a.elbow,.61);
      tube(cuff,a.elbow,.062,.048,skin);
      tube(a.shoulder,cuff,.089,.072,navy);
      const edge=mix(a.shoulder,cuff,.93);
      tube(edge,cuff,.073,.073,'#14283955');
    }
    // Continuous fabric yoke over the shoulder joints, with subtle folds.
    const back=add(chest,facing(turn),-.026);
    oval(back,.132,.236,turn,navy);
    for(const side of [-1,1]) {
      const seam=add(back,lateral(turn),side*.17);
      line(add(seam,facing(turn),-.068),add(seam,facing(turn),.062),.0028,'#94acb132');
      const fold=add(back,lateral(turn),side*.066);
      tube(add(fold,facing(turn),-.117),add(fold,lateral(turn),.038*side),.006,.001,'#07172977');
    }
    function forearms() {
      for(const a of p.arms) {
        tube(a.elbow,a.hand,.049,.031,skin);
        if(a.lead) {
          tube(mix(a.elbow,a.hand,.78),a.hand,.038,.044,ivory);
          oval(mix(a.elbow,a.hand,.80),.015,.019,turn,'#203133');
        }
      }
      const grip=add(hands,shaft,-.14);
      line(grip,club,.008,'#30373a');
      line(add(grip,[-.003,-.003,0]),add(club,[-.003,-.003,0]),.0035,'#e3ebed');
      tube(grip,add(hands,shaft,.10),.015,.012,'#171f23');
      if(putting) {
        line(add(club,[-.065,0,0]),add(club,[.055,0,0]),.016,metal);
      } else {
        const angle=Math.atan2(shaft[1],shaft[0]);
        const toe=add(club,facing(angle),-.067);
        const heel=add(club,facing(angle),.029);
        tube(heel,toe,.012,.026,metal);
        line(heel,toe,.004,'#e3ebed');
      }
      oval(lead.hand,.052,.047,turn,ivory);
      oval(trail.hand,.049,.045,turn,skin);
    }
    const raised=hands[2]>1.44;
    if(!raised) forearms();
    oval(neck,.107,.128,look,'#0c1b2c');
    oval(neck,.088,.100,look,skin);
    oval(add(neck,facing(look),-.039),.072,.097,look,'#2818094a');
    oval(head,.119,.105,look,'#39271c');
    for(const side of [-1,1]) oval(add(head,lateral(look),side*.104),.033,.017,look,skin);
    const brim=add(head,facing(look),.113);
    oval(brim,.087,.098,look,'#c1c3b8');
    oval(add(brim,facing(look),.006),.079,.096,look,'#f8f7ee');
    oval(head,.125,.111,look,ivory);
    for(let i=0;i<6;i++) {
      const v=facing(look+PI/6+i*PI/3);
      line(head,add(head,v,.105),.0014,'#7b817d55');
    }
    oval(head,.010,.010,0,ivory);
    if(raised) forearms();
    c.restore();
  };
})();
