"""Foreground-only Windows game client and guarded relative drag."""
import ctypes as c
from ctypes import wintypes as w
from threading import RLock
from time import monotonic
from collections import deque
import numpy as np
import cv2 as cv

u=c.WinDLL('user32',use_last_error=True)
g=c.WinDLL('gdi32',use_last_error=True)
try:u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
except AttributeError:u.SetProcessDPIAware()
def api(d,name,ret,*args):
    fn=getattr(d,name);fn.argtypes=args;fn.restype=ret
    return fn
find=api(u,'FindWindowW',w.HWND,w.LPCWSTR,w.LPCWSTR)
front=api(u,'GetForegroundWindow',w.HWND)
iconic=api(u,'IsIconic',w.BOOL,w.HWND)
rect=api(u,'GetClientRect',w.BOOL,w.HWND,c.POINTER(w.RECT))
origin=api(u,'ClientToScreen',w.BOOL,w.HWND,c.POINTER(w.POINT))
key=api(u,'GetAsyncKeyState',c.c_short,c.c_int)
at=api(u,'WindowFromPoint',w.HWND,w.POINT)
ancestor=api(u,'GetAncestor',w.HWND,w.HWND,w.UINT)
point=api(u,'GetCursorPos',w.BOOL,c.POINTER(w.POINT))
move=api(u,'SetCursorPos',w.BOOL,c.c_int,c.c_int)
button=api(u,'mouse_event',None,w.DWORD,w.DWORD,w.DWORD,w.DWORD,c.c_size_t)
dc=api(u,'GetDC',w.HDC,w.HWND)
free=api(u,'ReleaseDC',c.c_int,w.HWND,w.HDC)
mem=api(g,'CreateCompatibleDC',w.HDC,w.HDC)
dib=api(g,'CreateDIBSection',w.HANDLE,w.HDC,c.c_void_p,w.UINT,c.POINTER(c.c_void_p),w.HANDLE,w.DWORD)
select=api(g,'SelectObject',w.HANDLE,w.HDC,w.HANDLE)
delete=api(g,'DeleteObject',w.BOOL,w.HANDLE)
drop=api(g,'DeleteDC',w.BOOL,w.HDC)
copy=api(g,'BitBlt',w.BOOL,w.HDC,c.c_int,c.c_int,c.c_int,c.c_int,w.HDC,c.c_int,c.c_int,w.DWORD)
flush=api(g,'GdiFlush',w.BOOL)
TITLE='Last War-Survival Game'

def held(k):return bool(key(k)&0x8000)
def panic():return any(held(k) for k in (0x79,27,2))
def locate():
    h=find(None,TITLE)
    if not h or front()!=h or iconic(h):return None
    p=w.POINT();r=w.RECT()
    if not (origin(h,c.byref(p)) and rect(h,c.byref(r))):return None
    if r.bottom<620 or r.right<r.bottom*.69:return None
    return h,p.x,p.y,r.right,r.bottom

def capture(bounds):
    h,left,top,width,height=bounds
    size=round(height*740/1080)
    x=left+(width-size)//2
    source=dc(None);target=mem(source)
    info=(c.c_int32*11)(40,size,-height,0x200001)
    bits=c.c_void_p()
    bitmap=dib(source,info,0,c.byref(bits),None,0)
    old=select(target,bitmap) if bitmap else None
    try:
        if not old or not bits.value or not copy(target,0,0,size,height,source,x,top,0xcc0020):
            raise RuntimeError('游戏画面截取失败')
        flush()
        raw=(c.c_ubyte*(height*size*4)).from_address(bits.value)
        pixels=np.ctypeslib.as_array(raw).reshape(height,size,4)
        return cv.cvtColor(cv.resize(pixels,(740,1080)),cv.COLOR_BGRA2BGR)
    finally:
        if old:select(target,old)
        if bitmap:delete(bitmap)
        if target:drop(target)
        if source:free(None,source)

def cursor():
    a=w.POINT()
    if not point(c.byref(a)):raise RuntimeError('无法读取光标')
    return a.x,a.y

class Drag:
    def __init__(self):
        self.lock=RLock();self.down=False;self.bounds=None;self.pos=None
        self.last=0.;self.queue=deque();self.started=0.
    def up(self):
        with self.lock:
            if self.down:button(4,0,0,0,0)
            self.down=False;self.queue.clear()
    def safe(self):
        with self.lock:
            return not self.down or (not panic() and locate()==self.bounds and monotonic()-self.last<.24)
    def steer(self,bounds,p,target,gain,stop):
        with self.lock:
            now=monotonic()
            if panic() or stop.is_set() or locate()!=bounds:raise RuntimeError('已取消接管')
            h,x,y,wid,hei=bounds
            scale=hei/1080
            def place(dx):
                pt=(round(x+wid/2+dx*scale),round(y+868*scale))
                if ancestor(at(w.POINT(*pt)),2)!=h or stop.is_set() or panic() or locate()!=bounds:
                    raise RuntimeError('控制区域被遮挡或游戏失焦')
                if not move(*pt):raise RuntimeError('无法移动鼠标')
                self.pos=pt
            self.last=now
            if not self.down:
                if held(1):return
                self.bounds=bounds
                place(max(-190,min(190,p.pos/gain)))
                if locate()!=bounds or stop.is_set() or panic():return
                self.down=True;self.started=now;self.previous=p.pos
                button(2,0,0,0,0)
                return
            if self.bounds!=bounds or not held(1):raise RuntimeError('窗口变化或左键已松开')
            cx,cy=cursor()
            if abs(cx-self.pos[0])+abs(cy-self.pos[1])>max(12,scale*18):raise RuntimeError('手动移动鼠标，已交还控制')
            if now-self.started<.037:return
            # Account for movement already reflected in the new frame before
            # compensating for commands that are still in flight.
            observed=p.pos-self.previous
            self.previous=p.pos
            while self.queue and now-self.queue[0][0]>.093:self.queue.popleft()
            while self.queue and abs(observed)>1:
                t,d=self.queue[0]
                if d*observed<=0:break
                self.queue.popleft()
                if abs(observed)+4<abs(d):
                    self.queue.appendleft((t,d-observed))
                    break
                observed-=d
            pending=sum(dx*min(1,(.093-(now-t))/.037) for t,dx in self.queue)
            error=target-p.pos-pending
            if abs(error)<14:return
            dx=max(-93,min(93,error*.80/gain))
            old=(cx-x-wid/2)/scale
            if abs(old+dx)>305:
                self.up()
                return
            place(old+dx)
            self.queue.append((now,dx*gain))
