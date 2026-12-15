"""Lens response to the sun peeking through the cypress, in linear light.
Run with Blender's bundled Python and NumPy after rendering the drive.
"""
from pathlib import Path
import os, subprocess, sys
import numpy as np

def ease(a,b,t):
    u=np.clip((t-a)/(b-a),0,1)
    return u*u*(3-2*u)

def expose(rgb,t):
    h,w,_=rgb.shape
    # Project the sun from the photographed sky through the animated plane.
    pan=ease(5.7,10.8,t)
    widen=ease(1.2,6.9,t)
    width=314+78*widen+249*pan
    height=186+46*widen+148*pan
    sx=.5+(-23+175*widen-558*pan+.644*width)/453
    sy=.5-(30*ease(0,5,t)-137*ease(5,10,t)+.348*height)/(453*9/16)
    if sx>1.25:return rgb
    y,x=np.ogrid[:h,:w]
    dx=(x.astype('f')-sx*w)/w
    dy=(y.astype('f')-sy*h)/w
    radius=np.hypot(dx,dy)
    # Use the projected ball silhouette to shade the sun during transit.
    bx=.695-.16*ease(1,5,t)-.035*ease(5,7,t)
    by=.5+16/9*(-.047+.02*ease(1,5,t)-.103*ease(5.2,8.4,t)+.1*ease(9,12,t))
    dist=39-3*ease(0,5,t)+6*ease(5,8,t)+max(0,t-7.3)**3*4.2
    br=2.1335*62/(36*dist)
    edge=np.hypot(dx+sx-bx,dy+(sy-by)*h/w)-br
    visible=ease(-.01,.012,np.hypot(sx-bx,(sy-by)*h/w)-br)
    power=ease(1.22,.78,sx)*(.24+.76*visible)
    sharp=ease(8.4,11.3,t)
    angle=np.arctan2(dy,dx)
    # Diffraction from nine aperture blades. Broader in the defocused frames.
    rays=(.5+.5*np.cos(18*angle+.5))**22
    sun=(7*np.exp(-(radius/(.009+.017*(1-sharp)))**2)
         +.82*np.exp(-radius/.036)+.38*sharp*rays*np.exp(-radius/.066))
    veil=.23*np.exp(-radius/.16)+.046*np.exp(-radius/.43)
    glow=power*(sun*ease(-.001,.002,edge)+veil)
    # Reflections on the optical axis move opposite the source.
    ghosts=np.zeros((h,w,3),'f')
    for k,r,g,color in [(1.38,.017,.04,(1,.57,.2)),(1.82,.035,.033,(.4,.78,.66)),(2.63,.067,.022,(1,.44,.13))]:
        d=np.hypot(dx+k*(sx-.5),dy+k*(sy-.5)*h/w)/r
        ghosts+=(power*g*(.4*ease(1.2,.72,d)+np.exp(-90*(d-.86)**2)))[:,:,None]*np.array(color,'f')
    base=(rgb.astype('f')/255)**2.2
    energy=glow[:,:,None]*np.array([1,.66,.31],'f')+ghosts
    # Roll off highlights and keep a small amount of contrast through the veil.
    out=1-(1-base*(1-.14*power))*np.exp(-energy)
    return np.rint(out**(1/2.2)*255).astype('uint8')

if __name__=='__main__':
    work=Path(os.environ['GK_WORK'])
    for n in map(int,sys.argv[1:]):
        frame=work/f'f{n:03}.png'
        raw=subprocess.check_output(['ffmpeg','-v','error','-i',frame,'-f','rawvideo','-pix_fmt','rgb24','-'])
        w=round((len(raw)*16/27)**.5)
        rgb=expose(np.frombuffer(raw,'uint8').reshape(-1,w,3),n/12)
        subprocess.run(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{len(rgb)}',
                        '-i','-','-frames:v','1',work/f's{n:03}.png'],input=rgb.tobytes(),check=True)
