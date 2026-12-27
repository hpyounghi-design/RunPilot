"""Short horizon steering in projected road coordinates."""
import numpy as np
import cv2 as cv
from dataclasses import dataclass,replace
from sight import hud,player,objects,items,Obj
from projection import screen

names=dict(energy='体力',magnet='磁铁',shield='盾牌',shoe='鞋子',gold='金色小人',
           gate='旋转栏杆',saw='移动锯片',giant='巨人',pillar='尖刺柱',crowd='僵尸群',
           armored='护盾',magnetic='磁吸',boost='加速',super='金身')
def clip(x,a,b):return min(b,max(a,x))
def depth(y):return 1000/(310+y)
def advance(y,s):return 1000/max(.80,depth(y)-s)-310
def speed(p,buffs):
    return 1.32 if 'super' in buffs else (.88 if 'boost' in buffs or p.y<646 else .515)

class Tracks:
    def __init__(self):self.all=[]
    def update(self,obs,dt,rate,p):
        old=[replace(o,y=advance(o.y,dt*rate),age=o.age+dt) for o in self.all]
        for o in obs:
            matches=[t for t in old if t.kind==o.kind and abs(t.y-o.y)<max(46,o.y*.13)
                     and abs(t.x-o.x)<(95 if o.kind in ('pillar','giant') else 54)]
            if not matches:continue
            t=min(matches,key=lambda t:abs(t.x-o.x)+abs(t.y-o.y))
            old.remove(t)
            if o.kind=='pillar':
                o.vx=.55*t.vx+.45*clip((o.x-t.x)/max(.021,t.age),-470,470)
            if o.kind in items:o.x=.65*t.x+.35*o.x
        for t in old:
            if t.age>(.115 if t.kind in items else .19) or t.y>p.y+30:continue
            if any(o.kind==t.kind and abs(t.y-o.y)<50 for o in obs) and t.kind not in items:continue
            obs.append(t)
        self.all=obs
        return obs

X=np.array([-207,-180,-150,-120,-96,-65,-32,0,32,65,96,120,150,180,207],float)
STEP=.095
COUNT=17
D=np.abs(X[:,None]-X[None,:])
travel=.0027*D+.000018*D**2+.19*(D>0)+10000*(D>139)
radius=dict(crowd=151,pillar=81,saw=207,gate=177,giant=172)
def plan(p,obs,buffs,previous=None,strategy=0):
    # Each step compares all reachable lateral positions. Hazards occupy
    # several time slices to prevent driving through a group between steps.
    rate=speed(p,buffs)
    life=p.life
    value=dict(energy=14 if life<.42 else (8 if life<.90 else 2.7),
               magnet=9,shield=12 if 'armored' not in buffs else 1.4,gold=21,shoe=4.8)
    if strategy==1:value.update(energy=17,shield=14 if 'armored' not in buffs else 2,shoe=3.4)
    if strategy==2:value.update(shoe=7.8,gold=26)
    if 'magnetic' in buffs or 'super' in buffs:
        for k in value:value[k]=0.
    grid=np.zeros((COUNT,len(X)))
    events=[]
    for o in obs:
        good=o.kind in items
        hit=p.y-(81 if good else 42)
        eta=(depth(o.y)-depth(hit))/rate
        if eta>1.55 or eta<(-.07 if good else -.125):continue
        idx=clip(round((eta-.066)/STEP),0,COUNT-1)
        weight=(1-.31*max(eta,0))*(.88 if o.age else 1.)
        x=o.x
        if good:
            if not value[o.kind]:continue
            x=96*round(x/96)
            gain=np.maximum(0,1-(np.abs(X-x)/57)**2)
            grid[idx]-=gain*value[o.kind]*weight
        else:
            if 'super' in buffs and eta<.33:continue
            r=radius[o.kind]
            if o.kind=='pillar':
                x=clip(x+o.vx*clip(eta,0,.26),-180,180)
                r+=min(52,100*max(eta,0))
            dist=np.abs(X-x)
            # Rotating arms and saw slots can be crossed, but the far edge
            # is safer. Solid posts and the centre of crowds get full cost.
            cost=34 if o.kind in ('gate','saw') else 52
            if 'armored' in buffs:cost*=.71
            risk=np.clip((r+22-dist)/41,0,1)*cost
            if o.kind=='gate':risk+=np.clip((88-dist)/28,0,1)*38
            if o.kind=='crowd':risk+=np.maximum(0,(175-dist)/175)*5
            grid[idx]+=risk*weight
            if idx>0:grid[idx-1]+=risk*weight*.29
            if idx<COUNT-1 and eta>-.05:grid[idx+1]+=risk*weight*.33
        events.append((eta,o))
    pos=clip(p.pos,-207,207)
    if not events:return pos,'保持路线',[]
    costs=grid.copy()
    parent=[]
    for i in range(COUNT-2,-1,-1):
        q=travel+costs[i+1]
        costs[i]+=q.min(axis=1)
        parent.append(q.argmin(axis=1))
    delta=np.abs(X-pos)
    entry=costs[0]+.004*delta+.000022*delta**2+.20*(delta>20)+200*(delta>153)
    if previous is not None:entry+=np.minimum(np.abs(X-previous)*.009,.95)
    j=entry.argmin()
    route=[X[j]]
    for choices in reversed(parent):
        j=choices[j];route.append(X[j])
    # Start steering early without skipping earlier pickups or hazards.
    target=route[0]
    for i in range(1,6):
        if abs(target-pos)>60 or np.any(grid[:i]!=0):break
        target=route[i]
    eta,first=min(events,key=lambda a:a[0])
    msg=('争取' if first.kind in items and abs(first.x-target)<60 else
         ('规划路线 · ' if first.kind in items else '避开'))+names[first.kind]
    return float(target),msg,route

@dataclass
class Result:
    mode:str
    p:object=None
    buffs:object=None
    obs:object=None
    target:float=0
    msg:str=''
    route:object=None
class Brain:
    def __init__(self):
        self.tracks=Tracks();self.prev=None;self.last=None;self.time=None
    def step(self,f,now,strategy=0):
        mode,buffs=hud(f)
        if mode!='run':return Result(mode)
        dt=now-self.time if self.time is not None else 0
        if dt>.28:self.__init__();dt=0
        p=player(f,self.prev)
        if not p:return Result('lost')
        obs=self.tracks.update(objects(f,p),dt,speed(p,buffs),p)
        target,msg,route=plan(p,obs,buffs,self.last,strategy)
        self.prev=p;self.time=now;self.last=target
        return Result('run',p,buffs,obs,target,msg,route)

def draw(f,res):
    out=f.copy()
    if res.p is None:return out
    p=res.p
    for o in res.obs:
        color=(100,248,62) if o.kind in items else (44,76,255)
        pt=(screen(o.x,o.y),round(o.y))
        width=20 if o.kind in items else round(radius[o.kind]*(o.y+310)/1000)
        cv.line(out,(pt[0]-width,pt[1]),(pt[0]+width,pt[1]),color,4)
        cv.putText(out,o.kind,(max(5,pt[0]-39),pt[1]-12),0,.62,(0,0,0),4,cv.LINE_AA)
        cv.putText(out,o.kind,(max(5,pt[0]-39),pt[1]-12),0,.62,color,2,cv.LINE_AA)
    cv.rectangle(out,(p.x-38,p.bar-4),(p.x+38,p.y),(255,245,53),3)
    tx=round(370+res.target*(p.y+100)/800)
    cv.arrowedLine(out,(p.x,p.y+40),(tx,p.y+40),(255,250,24),6,tipLength=.18)
    cv.circle(out,(tx,p.y+40),9,(255,250,24),-1)
    return out
