"""Draw Sage's idle gear on a 240x240 LCD. Supports a configured RGB565 Linux framebuffer."""
import argparse
import math
from pathlib import Path
import re
import stat
import struct
import time
from PIL import Image,ImageDraw


def frame():
    image=Image.new("RGB",(240,240),"#0b1b2d")
    pen=ImageDraw.Draw(image)
    pen.ellipse((5,5,235,235),outline="#a6c7d7",width=3)
    pen.ellipse((11,11,229,229),outline="#3c7598",width=2)
    teeth=[]
    for j in range(16):
        for fraction,r in [(0,64),(.19,64),(.28,74),(.68,74),(.78,64)]:
            angle=2*math.pi*(j+fraction)/16
            teeth.append((120+math.sin(angle)*r,109-math.cos(angle)*r))
    pen.polygon(teeth,fill="#9dbccf",outline="#f5e1b3")
    pen.ellipse((67,56,173,162),fill="#152e45",outline="#e0c990",width=2)
    for angle in (0,120,240):
        t=math.radians(angle)
        pen.line((120,109,120+43*math.sin(t),109-43*math.cos(t)),fill="#8ab4ce",width=5)
    pen.ellipse((107,96,133,122),fill="#347fc4",outline="#f3d6a6",width=2)
    label="SAGE ONLINE"
    temp=Path("/sys/class/thermal/thermal_zone0/temp")
    if temp.is_file():
        try:label+="  %d C"%round(float(temp.read_text())/1000)
        except (OSError,ValueError):pass
    pen.text((120,200),label,anchor="mm",fill="#e0eef4")
    return image


def write_frame(path,image):
    import fcntl
    name=path.name
    if not re.fullmatch(r"fb[1-9][0-9]*",name) or path!=Path("/dev")/name or not stat.S_ISCHR(path.stat().st_mode):
        raise ValueError("Choose the dedicated round display device, such as /dev/fb1.")
    # fb_var_screeninfo is a sequence of native-endian uint32 fields here.
    with path.open("r+b",buffering=0) as fb:
        info=bytearray(256)
        fcntl.ioctl(fb,0x4600,info,True)
        x,y,vx,vy,ox,oy,bpp,gray=struct.unpack_from("=8I",info)
        bitfields=struct.unpack_from("=9I",info,32)
        if (x,y,bpp,gray)!=(240,240,16,0) or bitfields!=(11,5,0,5,6,0,0,5,0):
            raise ValueError("This driver targets a 240 x 240 RGB565 LCD framebuffer.")
        stride=int((Path("/sys/class/graphics")/name/"stride").read_text())
        if ox+x>vx or oy+y>vy or stride<(ox+x)*2:raise ValueError("Unexpected framebuffer layout.")
        data=bytearray(240*240*2)
        for i,(r,g,b) in enumerate(image.getdata()):
            struct.pack_into("=H",data,i*2,((r>>3)<<11)|((g>>2)<<5)|(b>>3))
        for row in range(240):
            fb.seek((oy+row)*stride+ox*2)
            fb.write(data[row*480:(row+1)*480])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--preview",type=Path);g.add_argument("--framebuffer",type=Path)
    a=p.parse_args()
    if a.preview:
        with a.preview.open("xb") as stream:frame().save(stream,"PNG")
    else:
        try:
            while True:
                write_frame(a.framebuffer,frame());time.sleep(30)
        except KeyboardInterrupt:pass
