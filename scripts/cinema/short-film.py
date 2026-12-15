"""Pack independent eight-frame sheets for seeking and an offline review film."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
work = Path(os.environ['GK_WORK'])
images = ROOT / 'images'
tour = images / 'tour'
tour.mkdir(exist_ok=True)
ff = ['ffmpeg', '-y', '-v', 'error']
raw = ['-f','rawvideo','-pix_fmt','rgb24','-s','960x540']

def frames(start,count):
    # sky.py writes RGB, Blender writes RGBA. Normalize before tiling.
    chunks = []
    while count:
        n = min(count,165-start) if start < 165 else count
        pattern = ('b' if start < 165 else 'c') + '%03d.png'
        chunks.append(subprocess.check_output(ff+['-start_number',str(start),'-i',work/pattern,
                      '-frames:v',str(n),*raw,'-']))
        count -= n
        start += n
    return b''.join(chunks)

def sheet(index,data):
    if len(data)!=960*540*3*8:
        raise ValueError(f'Incomplete sheet {index}')
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp)/'sheet.png'
        subprocess.run(ff+raw+['-i','-','-vf','tile=4x2','-frames:v','1',png],input=data,check=True)
        subprocess.run(['cwebp','-quiet','-q','74','-m','3',png,'-o',tour/f'{index:02}.webp'],check=True)

if __name__ == '__main__':
    with subprocess.Popen(ff+raw+['-r','48','-i','-','-c:v','libx264','-threads','5','-crf','17',
                          '-pix_fmt','yuv420p','-movflags','+faststart',images/'hole-18.mp4'],
                          stdin=subprocess.PIPE) as movie:
        for index in range(60):
            data = frames(8*index,8)
            sheet(index,data)
            movie.stdin.write(data)
        movie.stdin.close()
        if movie.wait():
            raise RuntimeError('Film export failed')
