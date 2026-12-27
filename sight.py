"""Visual observations of the central 740 x 1080 portion of the game."""
from dataclasses import dataclass
from pathlib import Path
import cv2 as cv
import numpy as np
from projection import S, py, iy, warp, norm, scale, screen

cv.setNumThreads(2)
def asset(name):
    data=(Path(__file__).resolve().parent/'assets'/(name+'.png')).read_bytes()
    return cv.imdecode(np.frombuffer(data,np.uint8),cv.IMREAD_COLOR)

def gray(f):return cv.cvtColor(f,cv.COLOR_BGR2GRAY)
def corr(a,b):return cv.minMaxLoc(cv.matchTemplate(a,b,cv.TM_CCOEFF_NORMED))[1]
icons={n:asset(n) for n in ('boost','magnetic','armored','super')}
meter,skate,zero=[gray(asset(k)) for k in ('meter','skate','zero')]

def hud(f):
    a=corr(gray(f[87:122,316:424]),meter)
    b=corr(gray(f[868:980,560:665]),skate)
    if a<.61 or (b<.49 and (a<.76 or cv.countNonZero(cv.inRange(f[885:963,570:656],(178,107,0),(255,255,198)))<330)):return 'wait',set()
    if corr(gray(f[59:88,325:417]),zero)>.922 and corr(gray(f[59:88,327:356]),zero[:,:22])>.91:return 'end',set()
    buffs=set()
    for i in range(4):
        y=149+58*i
        roi=f[y-25:y+26,590:640]
        if np.count_nonzero(roi[:,:,0]>170)<300:break
        for name,p in icons.items():
            if corr(roi,p)>.66:
                buffs.add(name)
                break
    return 'run',buffs

def boxes(mask):
    return [cv.boundingRect(c) for c in cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]]

@dataclass
class Player:
    x:float
    y:float
    life:float
    bar:int
    @property
    def pos(self):return (self.x-370)/max(.8,(self.y+100)/800)

def player(f,prev=None):
    # The left end stays fixed as stamina drains. Use the fill height to
    # distinguish pickup animations that briefly enlarge the health bar.
    mask=cv.inRange(f[345:680,104:650],(35,183,27),(146,255,139))
    candidates=[]
    for x,y,w,h in boxes(mask):
        if not 1<=w<=84 or not 6<=h<=18:continue
        if cv.countNonZero(mask[y:y+h,x:x+w])<.58*w*h:continue
        x+=104;y+=345
        if w<4 and y>620:continue
        if x<113 or x>570 or (380<=y<=396 and x<152):continue
        expected=60*(y+340)/922
        length=max(w,expected)
        if w>expected*1.08 or h>=13:length=max(length,expected*1.19)
        cx=round(x+length*.5)
        if abs(cx-370)>235:continue
        red=cv.inRange(f[y+h:y+61,cx-27:cx+29],(22,15,133),(156,136,255))
        hat=cv.countNonZero(red)
        stripe=f[y-3:y+1,x:x+int(length)]
        dark=cv.countNonZero(cv.inRange(stripe,(0,0,0),(100,100,135)))
        flame=cv.countNonZero(cv.inRange(f[y-12:y+54,cx+20:cx+73],(0,130,218),(165,255,255)))
        if hat<140 and flame<80:continue
        if dark<12 and hat<400:continue
        score=min(hat/500,2)+min(flame/160,1)+min(dark/60,1)+min(1,w/15)
        if prev:score-=min(2,abs(prev.bar-y)/70+abs(cx-prev.x)/160)
        feet=y+12+expected*1.94+(22 if length>expected*1.09 else 0)
        candidates.append((score,Player(cx,round(feet),min(1,w/length),y)))
    if candidates:return max(candidates,key=lambda z:z[0])[1]
    # At very low stamina, or behind the gold effect banner, use the
    # backpack with a red cap directly above and torch on its right.
    hsv=cv.cvtColor(f[410:730,100:635],cv.COLOR_BGR2HSV)
    for x,y,w,h in boxes(cv.inRange(hsv,(42,75,44),(82,255,192))):
        if not(16<=w<=72 and 15<=h<=62):continue
        x+=100+w//2;y+=410+h//2
        if abs(x-370)>222 or y<456:continue
        hat=cv.countNonZero(cv.inRange(f[y-73:y-21,x-29:x+29],(10,9,129),(156,139,255)))
        flame=cv.countNonZero(cv.inRange(f[y-114:y-31,x+17:x+76],(0,105,210),(176,255,255)))
        if hat<245 or flame<60:continue
        feet=y+46
        candidates.append((hat+min(600,flame),Player(x,feet,prev.life if prev else .1,feet-125)))
    return max(candidates,key=lambda z:z[0])[1] if candidates else None

# Single channel matching in the rectified view with a separate colour check.
def channels(p):
    return (cv.transform(p,np.array([[.83,0,-.83,128]],np.float32)),gray(p),
            cv.transform(p,np.array([[-.62,1.05,-.43,128]],np.float32)))
# key, channel, similarity, maximum mean colour error, vertical offset to ground
rules=[('shoe',0,.61,48,8),('energy',0,.63,46,8),('magnet',0,.57,50,8),
       ('shield',0,.69,39,7),('gold',0,.55,35,14),
       ('left',0,.58,47,22),('middle',0,.57,46,21),('right',0,.60,47,21),

       ('gate',0,.71,34,16),('saw',1,.60,31,5),('giant',0,.57,44,43)]
bank=[]
for name,c,t,d,dy in rules:
    p=asset(name)
    bank.append((name,c,t,d,dy,p,channels(p)[c]))
items={'energy','shoe','gold','magnet','shield'}
@dataclass
class Obj:
    kind:str
    x:float
    y:float
    score:float=1.
    vx:float=0.
    age:float=0.

def objects(f,pl):
    view=warp(f)
    layers=channels(view)
    limit=iy(pl.y)+16
    found=[];rows=[]
    hsv=cv.cvtColor(view,cv.COLOR_BGR2HSV)
    metal=cv.inRange(hsv,(90,0,38),(171,90,144))
    for u,v,w,h in boxes(cv.morphologyEx(metal,cv.MORPH_CLOSE,np.ones((6,5),np.uint8))):
        if not (20<=w<=64 and 42<=h<=86 and v+h<limit):continue
        if cv.countNonZero(metal[v:v+h,u:u+w])<570:continue
        x=(u+w/2-106)/S
        if abs(x)<204:found.append(Obj('pillar',x,py(v+h),.9))
    for k,c,t,d,dy,p,temp in bank:
        h,w=temp.shape
        roi=layers[c][12:min(limit,len(view))]
        matches=cv.matchTemplate(roi,temp,cv.TM_CCOEFF_NORMED)
        for _ in range(10):
            _,m,_,(u,v)=cv.minMaxLoc(matches)
            if m<t:break
            matches[max(0,v-h//2):v+h//2+1,max(0,u-w//2):u+w//2+1]=0
            v+=12
            a=u+w//2;b=v+h//2
            y=py(b+dy)
            if y>pl.y+28 or y<144:continue
            x=(a-106)/S
            if abs(x)>(133 if k in items else 216):continue
            patch=view[v:v+h,u:u+w]
            diff=cv.absdiff(patch,p)
            if sum(cv.mean(diff)[:3])>d*3:continue
            if k=='giant' and cv.countNonZero(cv.inRange(patch,(30,38,136),(150,162,255)))<1720:continue
            if k=='gate' and cv.countNonZero(cv.inRange(patch,(0,96,154),(111,183,243)))<115:continue
            if k in items:
                if k=='magnet' and m<.76:continue
                if k=='energy' and cv.countNonZero(cv.inRange(patch,(0,162,215),(190,255,255)))<7:continue
                if k=='energy' and (m<.76 or cv.countNonZero(cv.inRange(patch,(0,71,218),(132,223,255)))<66):continue
                if k=='magnet' and cv.countNonZero(cv.inRange(patch,(185,75,30),(255,205,145)))<33:continue
                if k in ('energy','gold'):
                    orange=cv.countNonZero(cv.inRange(patch,(0,70,158),(110,225,255)))
                    if orange<h*w*(.19 if k=='gold' else .26):continue
                if k=='gold' and cv.countNonZero(cv.inRange(patch,(0,95,138),(62,196,235)))<90:continue
                if k=='shield' and cv.countNonZero(cv.inRange(patch,(150,30,0),(255,138,111)))<55:continue
                if k=='shoe' and cv.countNonZero(cv.inRange(patch,(155,80,15),(255,220,151)))<28:continue
                if k=='magnet' and cv.countNonZero(cv.inRange(patch,(0,0,164),(142,111,255)))<23:continue
                if abs(x-pl.pos)<72 and y>pl.y-125 and k in ('gold','energy'):continue
                # Collectibles lie on three paths before being pulled by a magnet.
                lane=round(x/96)*96
                if abs(x-lane)>27:continue
                if any(o.kind in items and abs(o.x-x)<45 and abs(o.y-y)<38 and o.score>=m for o in found):continue
                found[:]=[o for o in found if not(o.kind in items and abs(o.x-x)<45 and abs(o.y-y)<38)]
            if k in ('left','middle','right'):
                center=x+{'left':83,'middle':0,'right':-83}[k]
                if abs(center)>130:continue
                # Exclude banners, the torch, white stripes and empty road.
                if cv.countNonZero(cv.inRange(patch,(28,21,148),(146,136,255)))<63:continue
                green=cv.countNonZero(cv.inRange(hsv[v:v+h,u:u+w],(32,27,68),(94,210,247)))
                if green<55:continue
                if abs(screen(x,py(b))-pl.x)<38 and abs(py(b)-pl.bar-48)<50:continue
                rows.append((center,y,m,k))
                continue
            k2=k
            if k=='gate' and abs(x-96*round(x/96))>26:continue
            if k=='saw':
                # The slot spans most of the road. Determine which end is open.
                line=layers[1][b+1:b+9]
                if not line.size:continue
                left=np.count_nonzero(line[:,24:74]<76)
                right=np.count_nonzero(line[:,138:188]<76)
                if max(left,right)<35:continue
                x=58 if right>left else -58
            found.append(Obj(k2,x,y,m))
    while rows:
        cx,cy,_,_=max(rows,key=lambda r:r[2])
        group=[r for r in rows if abs(r[0]-cx)<53 and abs(r[1]-cy)<max(31,.076*cy)]
        rows=[r for r in rows if r not in group]
        m=max(r[2] for r in group)
        if len(group)==1 and m<.79:continue
        x=sum(r[0] for r in group)/len(group)
        found.append(Obj('crowd',round(x/88)*88,sum(r[1] for r in group)/len(group),m))
    return found
