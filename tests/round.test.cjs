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

test('round controls play, pause, seek, rewind, replay and honor reduced motion',async()=>{
  // Deterministic animation clock and simulated scroll events for the DOM controller.
  const events={}, queue=[];
  const element=(extra={})=>({
    style:{}, dataset:{},attrs:{},visible:new Set(),
    setAttribute(name,value){this.attrs[name]=value},
    removeAttribute(name){delete this.attrs[name]},
    contains(target){return target===this},
    ...extra
  });
  const nodes=new Map();
  const find=selector=>{
    if(!nodes.has(selector)){
      const el=element({querySelector:find});
      el.classList={toggle(key,on){if(on)el.visible.add(key);else el.visible.delete(key)}};
      nodes.set(selector,el);
    }
    return nodes.get(selector);
  };
  const stage=find('.stage'), root=find('.round');
  const shots=[0,36,64,85].map(shot=>element({dataset:{shot}}));
  const windows=[...readFileSync('templates/home.html','utf8').matchAll(/data-window="([\d,.]+)"/g)]
    .map(match=>element({dataset:{window:match[1]},querySelector:()=>null}));
  stage.querySelectorAll=q=>q==='[data-window]'?windows:shots;
  stage.clientWidth=1280;stage.clientHeight=800;
  root.offsetHeight=8000;
  root.getBoundingClientRect=()=>({top:-env.scrollY});
  find('canvas').getContext=()=>({setTransform(){}});
  const media={matches:false,addEventListener(type,fn){events.motion=fn}};
  class Observer {observe(){}}
  const requests=[];
  let clock,now=0,shown;
  const env={
    scrollY:0,devicePixelRatio:2,matchMedia:()=>media,
    addEventListener:(type,fn)=>{events[type]=fn},
    document:{querySelector:find,querySelectorAll:()=>[],addEventListener(){}},
    Image:class { set src(path){requests.push(path);assert.ok(readFileSync(path).length);this.onload()} },
    ResizeObserver:Observer,IntersectionObserver:Observer,
    requestAnimationFrame:cb=>queue.push(cb),
    scrollTo({top}){env.scrollY=top;events.scroll()},
    GolfRound:{...window.GolfRound,render(ctx,w,h,t,art){clock=t;shown=art.sequence(window.GolfRound.sample(t)).index;return camera(w,h,t)}}
  };
  env.window=env;
  vm.runInNewContext(readFileSync('assets/story.js','utf8'),env);
  await new Promise(resolve=>setImmediate(resolve));
  const advance=n=>{for(let i=0;i<n&&queue.length;i++)queue.shift()(now+=25)};
  assert.ok(root.visible.has('ready'));
  assert.ok(requests.filter(path=>path.includes('launch/')).length<30);
  env.scrollTo({top:360});advance(100);
  assert.equal(shown,60);
  env.scrollTo({top:0});advance(100);
  assert.equal(shown,0);
  find('.watch').onclick();advance(100);
  assert.ok(clock>4 && clock<7);
  find('.toggle').onclick();advance(1);
  assert.equal(queue.length,0);
  shots[3].onclick();advance(100);
  assert.equal(clock,85);
  assert.equal(shown,875);
  assert.equal(find('.yardage').textContent,'20 ft');
  env.scrollTo({top:1440});advance(100);
  assert.equal(clock,20);
  assert.equal(shown,225);
  assert.equal(windows[0].style.opacity,1);
  find('.toggle').onclick();advance(2200);
  assert.equal(clock,100);
  assert.equal(find('.yardage').textContent,'Birdie');
  find('.toggle').onclick();advance(5);
  assert.ok(clock<1);
  media.matches=true;events.motion();advance(5);
  assert.equal(clock,0);
  assert.equal(root.style.height,'');
  assert.equal(root.visible.has('ready'),false);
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
