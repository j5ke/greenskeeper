"""Make independently decodable six-frame AVC groups and low-data WebP sheets.

Run in Blender's bundled Python after retina.py, or pass --follow during render.
"""
from pathlib import Path
import os, subprocess, sys, time, re, struct
import numpy as np

os.environ['GK_HD']='1'
import sky
from sky import WORK,ROOT
DEST=Path(os.environ.get('GK_STREAMS',ROOT/'images/flight'))
FF=['ffmpeg','-nostdin','-v','error','-y']
FOLLOW='--follow' in sys.argv

def ease(a,b,x):
    u=max(0,min(1,(x-a)/(b-a)))
    return u*u*(3-2*u)

def portrait_origin(i):
    # Use an independent moving film gate through the tee camera orbit.
    # In flight the optical axis stays centered on both displays.
    if i>=50:return 320
    v=i*1.6
    t=(2*v if v<18 else 36+(v-18)*15/16 if v<34 else
       51+(v-34)*19/36 if v<70 else 70+(v-70)*.9)/12
    x=.695-.16*ease(1,5,t)-.035*ease(5,7,t)
    x+=.5*ease(74,80,v)-x*ease(74,80,v)
    return round(1280*x-320-20*(1-ease(0,34,v)))

def wait(path):
    if FOLLOW:
        while not path.exists() or time.time()-path.stat().st_mtime<1:
            time.sleep(2)

def master(i):
    path=WORK/f'{"m" if i<50 else "c"}{i:03}.png'
    wait(path)
    if 50<=i<=102:
        if i<63:wait(WORK/f'm{i:03}.png')
        if not hasattr(sky,'plate'):sky.plate=sky.read(ROOT/'images/tee.webp')[:,:,:3]
        return np.rint(255*np.clip(sky.chase(i),0,1)).astype('uint8')
    raw=subprocess.check_output(FF+['-i',path,'-pix_fmt','rgb24','-f','rawvideo','-'])
    return np.frombuffer(raw,np.uint8).reshape(1280,1280,3)

def write(path,data):
    tmp=path.with_suffix('.part')
    tmp.write_bytes(data)
    tmp.replace(path)

def encode(gate,frames,index):
    folder=DEST/gate
    folder.mkdir(parents=True,exist_ok=True)
    h,w=frames[0].shape[:2]
    raw=b''.join(f.tobytes() for f in frames)
    inp=FF+['-f','rawvideo','-s',f'{w}x{h}','-pix_fmt','rgb24','-r','30','-i','-']
    if index==0:
        poster=subprocess.check_output(inp+['-frames:v','1','-c:v','png','-f','image2pipe','-'],input=raw)
        write(folder/'poster.webp',subprocess.check_output(
            ['cwebp','-quiet','-q','90','-m','5','-o','-','--','-'],input=poster))
    # No B frames. Each access unit starts with an AUD. The first contains
    # SPS/PPS and an IDR so seeking never depends on another download.
    stream=subprocess.check_output(inp+['-vf','scale=out_color_matrix=bt709,format=yuv420p',
        '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
        '-c:v','libx264','-threads','3','-profile:v','high','-level:v','3.2',
        '-preset','fast','-crf','18','-bf','0','-x264-params','aud=1:scenecut=0:keyint=6',
        '-f','h264','-'],input=raw)
    offsets=[m.start() for m in re.finditer(b'\x00\x00\x00\x01\x09',stream)]
    assert len(offsets)==6 and offsets[0]==0
    offsets.append(len(stream))
    sizes=[offsets[i+1]-offsets[i] for i in range(6)]
    write(folder/f'{index:02}.bin',struct.pack('>6I',*sizes)+stream)
    # Compact and legacy variants share the same framing and frame clock.
    for size,q,suffix in [(('360:720' if gate=='portrait' else '640:360'),65,''),(f'{w}:{h}',88,'-hd')]:
        png=subprocess.check_output(inp+['-vf',f"scale={size}:flags=lanczos,tile=3x2",
                          '-frames:v','1','-c:v','png','-f','image2pipe','-'],input=raw)
        data=subprocess.check_output(['cwebp','-quiet','-m','4','-q',str(q),'-o','-','--','-'],input=png)
        write(folder/f'{index:02}{suffix}.webp',data)

def batch(index):
    frames=[master(i) for i in range(6*index,6*index+6)]
    mobile=[]
    for j,img in enumerate(frames):
        x=portrait_origin(6*index+j)
        mobile.append(img[:,x:x+640])
    encode('portrait',mobile,index)
    encode('wide',[f[280:1000] for f in frames],index)
    print('Encoded',index,flush=True)

if __name__=='__main__':
    for i in range(int(os.getenv('FIRST',0)),int(os.getenv('END',50))):
        batch(i)
