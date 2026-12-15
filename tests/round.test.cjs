const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const vm = require('node:vm');

const window = {};
for (const script of ['round']) {
  vm.runInNewContext(readFileSync('assets/'+script+'.js','utf8'),{window});
}
const {position,camera,render,plays}=window.GolfRound;

test('shot endpoints meet the next address, with a 20-foot putt finishing in the cup',()=>{
  let previous={x:360,y:53,z:0};
  for(const [i,[start,hit,end,x,y]] of plays.entries()) {
    for(const t of [start,hit]) {
      const p=position(i,t);
      assert.equal(p.x,previous.x);
      assert.equal(p.y,previous.y);
      assert.equal(p.z,0);
    }
    previous=position(i,end);
    assert.equal(previous.x,x);
    assert.equal(previous.y,y);
    assert.equal(previous.z,0);
    assert.equal(camera(1280,800,hit).phase,.65);
  }
  assert.equal(previous.x,337);
  assert.equal(previous.y,2018);
  assert.ok(Math.abs((2018-plays[2][4])/(4*.3048)-20)<1e-8);
});

test('second shot passes just left of the measured fairway bunker lip',()=>{
  let nearest=Infinity;
  for(let t=41.2;t<=57;t+=.002) {
    const p=position(1,t);
    if(p.y>1506 && p.y<1510) nearest=Math.min(nearest,(381-p.x)/4);
  }
  assert.ok(nearest>0 && nearest<2);
});

test('portrait, landscape, and ultrawide crops keep the subject and cover the viewport',()=>{
  for (const [width,height] of [[320,640],[390,844],[844,390],[768,1024],[1440,900],[3440,1440]]) {
    let last=0;
    for(let step=120;step<=980;step++){
      const t=step/10;
      const {focus,x,y,width:w,height:h}=camera(width,height,t);
      assert.ok(x<=0 && y<=.01 && x+w>=width-.01 && y+h>=height-.01);
      assert.ok(Math.abs(w/h-16/9)<1e-6);
      if(t>=88.9) {
        assert.ok(focus.y>=last-.001,'putt at '+t);
        last=focus.y;
      }
      if(t===36 || t===64 || t===85){
        const subject=x+w*(t===85?.605:.62);
        assert.ok(subject>width*.25 && subject<width*.75);
      }
    }
  }
});

test('frame schedule is continuous in each camera, holds the finish and seeks the correct files',()=>{
  const {sample,source}=window.GolfRound;
  assert.equal(sample(0),0);
  assert.equal(sample(5),60);
  assert.equal(sample(11.99),144);
  assert.equal(source(sample(12)),'images/round/0120.webp');
  assert.equal(source(sample(41.2)),'images/round/0412.webp');
  assert.equal(source(sample(68.6)),'images/round/0686.webp');
  assert.equal(source(sample(88.9)),'images/round/0889.webp');
  assert.equal(source(sample(95)),'images/round/0950.webp');
  assert.equal(sample(98),sample(100));
  assert.equal(new Set(Array.from({length:10001},(_,n)=>sample(n/100))).size,1006);
});

test('scrubbing backwards reproduces the same canvas commands without unbalanced state or non-finite arguments',()=>{
  const art={address:'poster',sequence:index=>({index,image:'frame'+index})};
  function trace(time) {
    let depth=0;
    const commands=[];
    const ctx=new Proxy({globalAlpha:1},{
      get(obj,key){
        if(key in obj)return obj[key];
        return (...args)=>{
          if(key==='save')depth++;
          if(key==='restore')depth--;
          for(const arg of args) if(typeof arg==='number')assert.ok(Number.isFinite(arg));
          commands.push([key,...args]);
          if(key.startsWith('create'))return {addColorStop(){}};
        };
      }
    });
    render(ctx,1280,800,time,art);
    assert.equal(depth,0);
    return JSON.stringify(commands);
  }
  const samples=[0,4,5,6,10,12,15,20,33,40,41.2,44,50,65,70,75,80,85,88.9,91,94,95.5,99];
  const forward=samples.map(trace);
  assert.deepEqual(samples.reverse().map(trace),forward.reverse());
});

test('scroll, decoding, crop, chapters and replay share the same reversible timeline',async()=>{
  const events={}, nodes=new Map(), classes=new Set(), queue=[], decoding=new Map(), draws=[];
  let observer, now=0;
  function find(selector) {
    if(!nodes.has(selector)) nodes.set(selector,{
      querySelector:find,style:{setProperty(){}},hidden:false,
      focus(){document.activeElement=this},
      classList:{toggle(name,on){if(on)classes.add(name);else classes.delete(name)}}
    });
    return nodes.get(selector);
  }
  const document={querySelector:find,querySelectorAll:()=>[],addEventListener(type,handler){events[type]=handler}};
  const watch=find('.watch'), controls=find('.controls');
  watch.contains=()=>false;
  controls.contains=el=>el===find('.toggle')||el===find('.close');
  find('.flight-phone').querySelectorAll=()=>[find('home'),find('studio'),find('share')];
  find('canvas').getContext=()=>({
    setTransform(){},fillRect(){},beginPath(){},arc(){},stroke(){},createLinearGradient(){return {addColorStop(){}}},
    drawImage(img,x,y,w,h,dx,dy,dw,dh) {
      assert.ok(dx<=1e-6 && dx+dw>=389.99);
      draws.push({frame:8*Number(img.src.slice(-7,-5))+x/960+y/540*4,dx,dw});
    }
  });
  const media={matches:false,addEventListener(type,fn){events.motion=fn}};
  const env={
    Image:class{decode(){return new Promise(resolve=>decoding.set(this.src,resolve))}},
    document,cancelAnimationFrame(){queue.length=0},requestAnimationFrame(fn){queue.push(fn);return 1},
    scrollY:0,scrollTo({top}){env.scrollY=top},addEventListener:document.addEventListener,
    matchMedia:()=>media,ResizeObserver:class{observe(){}},
    IntersectionObserver:class {constructor(fn){observer=fn}observe(){}}
  };
  const stage=find('.stage'),root=find('.round');
  stage.offsetHeight=844;
  stage.offsetWidth=390;
  root.offsetHeight=3376;
  root.getBoundingClientRect=()=>({top:-env.scrollY});
  const chapters=Array.from(readFileSync('templates/home.html','utf8').matchAll(/data-frames="([0-9,]+)"/g),
    m=>({style:{},dataset:{frames:m[1]}}));
  stage.querySelectorAll=()=>chapters;
  env.window=env;
  vm.runInNewContext(readFileSync('assets/story.js','utf8'),env);
  function step() { if(queue.length) queue.shift()(now+=16); }
  async function settle(){
    for(let i=0;i<100 && (queue.length||decoding.size);i++){
      step();
      assert.ok(decoding.size<=3);
      const requests=[...decoding.values()];
      decoding.clear();
      requests.reverse().forEach(resolve=>resolve());
      await new Promise(resolve=>setImmediate(resolve));
    }
    assert.equal(queue.length+decoding.size,0);
  }
  function scroll(frame){env.scrollY=frame/479*2532;events.scroll()}
  step();
  scroll(242);step();
  scroll(0);await settle();
  assert.equal(draws.at(-1).frame,0);
  for(const frame of [44,66,90,110,130,180,280,360,280,180,130,110,90,66,44]){
    scroll(frame);await settle();
    const {frame:rendered,dx,dw}=draws.at(-1);
    assert.ok(Math.abs(rendered-frame)<=1);
    if(frame>=80) assert.ok(Math.abs(dx+.5*dw-195)<.5);
    if(frame>=180)assert.equal(chapters[[180,280,360].indexOf(frame)].style.opacity,1);
  }
  find('.toggle').onclick();step();
  assert.equal(find('.toggle').textContent,'Pause');
  events.wheel({target:stage});
  assert.equal(find('.toggle').textContent,'Play');
  scroll(479);await settle();
  assert.equal(find('.memory').hidden,false);
  assert.equal(find('.yardage').textContent,'Birdie');
  watch.onclick();step();
  observer([{isIntersecting:false}]);
  assert.equal(find('.toggle').textContent,'Play');
  media.matches=true;
  events.motion();
  assert.equal(classes.has('scrub'),false);
  assert.equal(find('.intro').inert,false);
});

test('a direct route to the app remains available above the short tour',()=>{
  const html=readFileSync('templates/home.html','utf8');
  assert.match(html,/<canvas width="960" height="540"/);
  assert.match(html,/href="#your-game".*Explore the app/);
  assert.match(readFileSync('assets/story.css','utf8'),/height:400svh/);
});

test('macro frames cover the viewport and draw a single ball through impact',()=>{
  for(const [width,height] of [[390,844],[920,1000],[1024,768],[1440,900],[3440,1440]]) {
    for(let i=0;i<=137;i++) {
      const images=[];
      const ctx=new Proxy({}, {get(o,k){
        if(k==='drawImage')return (...args)=>images.push(args);
        if(k.startsWith('create'))return ()=>({addColorStop(){}});
        return ()=>{};
      }});
      render(ctx,width,height,i/12,{sequence:index=>({image:i,index})});
      assert.equal(images.length,1);
      const [frame,x,y,w,h]=images[0];
      assert.equal(frame,i);
      assert.ok(x<=0 && x+w>=width-.01 && y+h>=height-.01);
      if(width/height>.92 || i>=60) assert.ok(y<=.01);
    }
  }
});

test('every shot frame exists and has a WebP signature',()=>{
  for(let i=1;i<=1005;i++){
    const frame=readFileSync(window.GolfRound.source(i));
    assert.equal(frame.toString('ascii',8,12),'WEBP');
  }
});

test('iron shots leave the face continuously and stay close through the finish',()=>{
  for (const i of [1,2]) {
    const [,hit,rest]=plays[i];
    const start=position(i,hit);
    const metres=t=>{
      const p=position(i,t);
      return Math.hypot(p.x-start.x,p.y-start.y)/4;
    };
    assert.ok(metres(hit+.1)>0);
    assert.ok(metres(hit+1.4)<.25);
    assert.ok(metres(hit+2.3)<1);
    let previous=0;
    for(let n=1;n<=1000;n++) {
      const distance=metres(hit+(rest-hit)*n/1000);
      assert.ok(distance>previous);
      previous=distance;
    }
  }
});

test('the compact film contains 480 frames in 60 four-by-two WebP sheets',()=>{
  for(let i=0;i<60;i++){
    const sheet=readFileSync('images/tour/'+String(i).padStart(2,'0')+'.webp');
    assert.equal(sheet.toString('ascii',8,16),'WEBPVP8 ');
    assert.equal(sheet.readUInt16LE(26)&0x3fff,3840);
    assert.equal(sheet.readUInt16LE(28)&0x3fff,1080);
  }
});
