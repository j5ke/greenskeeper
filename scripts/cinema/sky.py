"""Composite a fixed sunset behind the headland, using the chase lens projection."""
from pathlib import Path
import numpy as np
import subprocess,os,sys
from math import tan, radians, sin,cos

ROOT=Path(__file__).resolve().parents[2]
WORK=Path(os.environ["GK_WORK"])
HD=os.getenv("GK_HD")=="1"
W,H=(1280,1280) if HD else (960,540)
aspect=W/H
Y,X=np.ogrid[:H,:W]
x=X.astype('f')/W
y=Y.astype('f')/H
def ease(a,b,v):
    t=np.clip((v-a)/(b-a),0,1)
    return t*t*(3-2*t)

def read(p):
    data=subprocess.check_output(['ffmpeg','-v','error','-i',p,'-vf',f'scale={W}:{H}','-pix_fmt','rgba','-f','rawvideo','-'])
    return np.frombuffer(data,'uint8').reshape(H,W,4).astype('f')/255

def write(p,rgb):
    data=np.rint(np.clip(rgb,0,1)*255).astype('uint8')
    subprocess.run(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}',
                    '-i','-','-frames:v','1',p],input=data.tobytes(),check=True)

def blur(im,r):
    if r<=0:return im
    for axis in [0,1,0,1]:
        pad=[(0,0)]*3
        pad[axis]=(r+1,r)
        a=np.cumsum(np.pad(im,pad,mode='edge'),axis=axis,dtype='f')
        im=(a[2*r+1:]-a[:-2*r-1] if axis==0 else a[:,2*r+1:]-a[:,:-2*r-1])/(2*r+1)
    return im

def chase(frame):
    n=frame*(.8 if HD else .5)-64
    img=read(WORK/f'c{frame:03}.png')
    rgb=img[:,:,:3]
    el=radians(-4.4+76*ease(-13,22,n))
    cy=.5-.082*(1-ease(-17,8,n))*aspect
    az=-.15*ease(-4,42,n)
    horizon=cy-tan(el)*38/36*aspect
    # Track the same sun in world space until the camera pitches it out of view.
    sx=.548-az
    sy=cy-tan(el+radians(4.85))*38/36*aspect
    distance=.242*(181/.242)**ease(-24,17,n)
    radius=((.021335/(distance*36/38))**4+.0065**4)**.25
    screen=np.hypot(x-.5,(y-cy)*H/W)
    mask=ease(radius-.001,radius+.001,screen)
    dx=x-sx
    dy=(y-sy)*H/W
    r=np.hypot(dx,dy)
    # Sky and ground share the same horizon extinction. Use the plate's high clouds.
    tint=np.array([1,.68,.355],'f')
    lift=np.clip((horizon-y)*1.75,0,1)
    sky=tint[None,None,:]*(1-lift[...,None])+np.array([.235,.33,.45],'f')*lift[...,None]
    clouds=plate[np.clip((((y-horizon)*16/(9*aspect)+.62)*230*W/960).astype(int),0,165*W//960),((.456+x*.235)*W).astype(int)]
    sky=sky*(.54+.59*clouds)
    warm=1-ease(-6,18,n)
    rgb=rgb*(1-warm*np.array([.07,.36,.51],'f'))
    haze=np.exp(-np.maximum(0,y-horizon)*6.8)*warm
    air=tint[None,None,:]*(.63+.24*np.exp(-abs(dx)*4)[...,None])
    rgb=rgb*(1-.77*haze[...,None])+air*(.77*haze[...,None])
    skyMix=img[:,:,3:]
    bg=sky*(1-skyMix)+rgb*skyMix
    # Keep the silhouette crisp while the far shore comes through focus.
    ball=img[:,:,:3]*(1-warm*np.array([0,.06,.16],'f'))
    if n < -9 and (not HD or frame<63):
        # Register the macro lens to the tracking lens. Resample the printed
        # surface inside ONE silhouette so the dimples keep rotating.
        index=79+(frame*1.6-80)*.9 if HD else frame-1
        path=WORK/f'm{frame:03}.png' if HD else ROOT/f'images/launch/{index:03}.webp'
        old=read(path)[:,:,:3]
        t=index/12
        ox=.535-.035*ease(5,7,t)
        oy=.5+aspect*(-.027-.103*ease(5.2,8.4,t))
        dist=36+6*ease(5,8,t)+max(0,t-7.3)**3*4.2
        size=2.1335*62/36/dist
        ratio=(size-.003)/radius
        oldBall=old[np.rint(np.clip((oy+(y-cy)*ratio)*H,0,H-1)).astype(int),
                    np.rint(np.clip((ox+(x-.5)*ratio)*W,0,W-1)).astype(int)]
        mix=ease(-19,-14,n) if HD else ease(-17,-9,n)
        ball=oldBall*(1-mix)+ball*mix
        if n<-16:
            # Fill behind the receding outline from the defocused plate.
            a=ease(-24,-16,n)
            outer=np.maximum(1,(size+.006)/np.maximum(screen,.001))
            backdrop=old[np.clip((oy+(y-cy)*outer)*H,0,H-1).astype(int),
                         np.clip((ox+(x-.5)*outer)*W,0,W-1).astype(int)]
            bg=backdrop*(1-a)+bg*a
    if n < -4:
        bg=blur(bg,round(W/96*ease(-24,-18,n)*(1-ease(-22,-4,n))))
    backlight=ease(-22,-15,n)*(1-ease(-10,0,n))
    ball*=1-.46*backlight*ease(0,.055,r)[...,None]
    bg=bg*mask[...,None]+ball*(1-mask[...,None])
    # Broad veiling glare, a small solar disc, and five aperture blades.
    vis=ease(-.011,.011,np.hypot(sx-.5,(sy-cy)*H/W)-radius)
    angle=np.arctan2(dy,dx)
    rays=(.5+.5*np.cos(angle*10+.5))**34*(.66+.34*np.cos(angle*4))
    flash=4*vis*(1-vis)
    disk=6*np.exp(-(r/.008)**2)+.78*np.exp(-r/.043)+(.19+.39*flash)*rays*np.exp(-r/.061)
    veil=vis*(.26*np.exp(-r/.15)+.045*np.exp(-r/.41))
    glow=vis*mask*disk+veil
    edge=np.exp(-np.abs(screen-radius)*620)*np.exp(-r/.065)
    glow+=(.18+1.9*flash)*edge*ease(-22,-16,n)
    result=(1-(1-np.clip(bg,0,1)**2.2)*np.exp(-glow[...,None]*np.array([1,.66,.32],'f')))**(1/2.2)
    return result

if __name__=='__main__':
    plate=read(ROOT/'images/tee.webp')[:,:,:3]
    for frame in map(int,sys.argv[1:]):
        write(WORK/f'b{frame:03}.png',chase(frame))
