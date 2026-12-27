import unittest
from unittest.mock import patch
import numpy as np
from threading import Event
from sight import asset, objects
import cv2 as cv
import desktop as win
from pilot import Brain, Obj, items, plan, radius
from session import Session
from sight import Player

def crop(i):
    """Synthetic HUD and moving track. No local video or desktop is required."""
    f = np.full((1080, 740, 3), (88, 101, 117), np.uint8)
    if i < 32:
        return f
    f[94:115, 327:414] = asset("meter")
    f[888:964, 579:647] = asset("skate")
    if i == 4260:
        f[63:84, 330:411] = asset("zero")
        return f
    f[413:462, 419:462] = cv.resize(asset('shoe'), (43, 49))
    f[580:595, 283:348] = 15
    f[582:592, 285:338] = (80, 240, 86)
    f[598:635, 296:337] = (74, 69, 205)
    f[220 + i % 15 * 10:246 + i % 15 * 10, 310:430] = 205
    return f

bounds=(55,0,0,1568,1080)
class Fake:
    def __init__(self):
        self.xy=(0,0);self.clicks=[];self.mouse=[];self.down=False;self.focus=True
        self.hot=False;self.world=None;self.time=30
    def button(self,what,*_):
        self.clicks.append(what);self.down=what==2
    def move(self,x,y):
        self.mouse.append((x,y));self.xy=(x,y)
        return True
    def capture(self,_):
        x=next(self.frames)
        if isinstance(x,np.ndarray):self.last=x;return x
        if x=='blur':self.focus=False;return self.last
        if x=='stop':self.hot=True;return self.last
        if x=='freeze':return self.last
        self.last=x
        return x
    def mock(self):
        return patch.multiple(win,move=self.move,button=self.button,cursor=lambda:self.xy,
            ancestor=lambda *_:55,at=lambda *_:55,held=lambda k:self.down if k==1 else False,
            locate=lambda:bounds if self.focus else None,capture=self.capture,panic=lambda:self.hot)

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.intro=[crop(i) for i in [0,16,21,22,23,24,25]]
        cls.frames=[crop(i) for i in range(50,63)]
        cls.end=crop(4260)
    def test_hud(self):
        for h in [720,900,1080,1727]:
            for i in [80,805,2012,3220,3820,4160,4260]:
                f=cv.resize(cv.resize(crop(i),(round(740*h/1080),h)),(740,1080))
                self.assertEqual(Brain().step(f,1).mode,'end' if i==4260 else 'run',(i,h))
    def test_detections(self):
        p = Player(370, 710, .6, 582)
        for k in sorted(items):
            view = np.full((389, 212, 3), (88, 101, 117), np.uint8)
            template = asset(k)
            h, w = template.shape[:2]
            view[155:155+h, 106-w//2:106-w//2+w] = template
            with patch("sight.warp", return_value=view):
                self.assertIn(k, {o.kind for o in objects(crop(80), p)})
    def test_priority(self):
        p=Player(370,710,.2,582)
        for k in items:
            self.assertGreater(plan(p,[Obj(k,96,500)],set())[0],50)
            self.assertEqual(plan(p,[Obj(k,96,500)],{'magnetic'})[0],0)
        self.assertLess(plan(p,[Obj('energy',-96,525),Obj('shoe',96,525)],set())[0],0)
        for k in radius:
            route=plan(p,[Obj(k,0,525),Obj('shoe',0,490)],set())[2]
            self.assertGreaterEqual(abs(route[3]),110,k)
    def go(self,frames,auto=True):
        s=Session(auto,0,1.)
        f=Fake();f.frames=iter(frames)
        with f.mock():
            s.start();s.thread.join(4)
            self.assertFalse(s.thread.is_alive())
            self.assertFalse(f.down)
            self.assertTrue(s.reason)
        return f,s
    def test_exit(self):
        f,s=self.go(self.intro+self.frames+[self.end])
        self.assertIn('结束',s.reason)
        self.assertEqual(f.clicks,[2,4])
        self.assertGreater(len(f.mouse),2)
    def test_readonly(self):
        f,s=self.go(self.frames+[self.end],False)
        self.assertFalse(f.clicks or f.mouse)
    def test_countdown(self):
        f,s=self.go(self.intro+[self.end])
        self.assertFalse(f.clicks or f.mouse)
    def test_emergency(self):
        for case in ('blur','stop','freeze'):
            f,s=self.go(self.frames+[case]*100)
            self.assertEqual(f.clicks,[2,4])
            self.assertTrue(any(k in s.reason for k in ('窗口','停止','取消','失焦','画面')),s.reason)
    def test_control(self):
        for latency in (1,2):
            f=Fake()
            with f.mock(),patch.object(win,'monotonic',lambda:f.time):
                s=win.Drag();p=Player(370,700,1.,580)
                history=[0]*latency
                for tx in [190,-175,0,96,-96]:
                    for i in range(18):
                        p.x=370+history.pop(0)
                        s.steer(bounds,p,tx,1,Event())
                        history.append(f.xy[0]-784)
                        f.time+=1/30
                    self.assertLess(abs(p.pos-tx),23,(latency,tx,p.pos))
                s.up()
if __name__=='__main__':unittest.main(verbosity=2)
