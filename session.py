from threading import Event,Thread
from time import monotonic
from queue import Queue,Empty,Full
import traceback
import cv2 as cv
from pilot import Brain,draw,names
import desktop as win

class Session:
    def __init__(self,auto,strategy,gain):
        self.auto=auto;self.strategy=strategy;self.gain=gain
        self.stop=Event();self.drag=win.Drag();self.updates=Queue(2)
        self.status='请把游戏切到前台';self.reason=''
        self.thread=Thread(target=self.loop,daemon=True)
    def start(self):
        self.thread.start()
        Thread(target=self.guard,daemon=True).start()
    def cancel(self,reason='已停止，鼠标由你控制'):
        if not self.stop.is_set():self.reason=reason
        self.stop.set()
        self.drag.up()
    def guard(self):
        while not self.stop.wait(.012):
            if win.panic() or not self.drag.safe():
                self.cancel('紧急停止或窗口变化，已释放左键')
                return
    def loop(self):
        try:self.run()
        except Exception as error:
            traceback.print_exc()
            self.cancel(str(error))
        finally:self.cancel()
    def run(self):
        brain=Brain()
        start=last_ui=changed=monotonic()
        active=False;stable=0;old=None;prior=None;confirm=start;last_seen=start
        while not self.stop.is_set():
            now=monotonic()
            bounds=win.locate()
            if active and bounds!=prior:
                self.cancel('游戏失焦或窗口移动，已停止');return
            if not active and now-start>120:
                self.cancel('等待超时，按 F9 重新准备');return
            if not bounds:
                stable=0;self.status='等待游戏前台显示，窗口高度至少 620 像素'
                self.stop.wait(.10);continue
            if bounds!=prior:
                brain=Brain();old=None;stable=0;prior=bounds;changed=now
            f=win.capture(bounds)
            small=cv.resize(f[200:780,210:530],(80,100))
            if old is None or cv.mean(cv.absdiff(small,old))[1]>.72:
                changed=now
            old=small
            if active and now-changed>.42:
                self.cancel('画面停止更新，已释放鼠标');return
            if active and changed != now:
                # Never reapply a drag correction to the same frame.
                if now - changed > .15:
                    self.drag.up()
                self.stop.wait(.008)
                continue
            r=brain.step(f,now,self.strategy)
            if self.stop.is_set():break
            if r.mode=='end':
                self.cancel('体力耗尽，本局结束');return
            if r.mode!='run':
                self.drag.up()
                stable=0
                self.status='等待起跑画面' if r.mode=='wait' else '等待人物清晰显示'
                if active and (r.mode=='wait' or now-last_seen>.28):
                    self.cancel('已离开赛道或人物持续丢失');return
                self.stop.wait(.022);continue
            last_seen=now
            # Never arm on a frozen screenshot or the opening banner.
            if not active and not (460<=r.p.y<=746):
                stable=0;continue
            if stable==0:confirm=now
            if changed==now:stable+=1
            if not active and (stable<4 or now-confirm<.112 or now-changed>.10):
                self.status='正在确认人物与赛道';continue
            if not active and win.held(1) and self.auto:
                self.status='请松开左键，等待接管';continue
            if win.locate()!=bounds:
                self.cancel('窗口位置已变化');return
            active=True
            if self.auto:
                if monotonic()-now>.16:
                    self.cancel('处理延迟过高，已停止');return
                self.drag.steer(bounds,r.p,r.target,self.gain,self.stop)
            if now-last_ui>=.105:
                last_ui=now
                self.status=('自动跑酷' if self.auto else '仅观察')+'  ·  '+r.msg
                buffs='  '.join(names[k] for k in sorted(r.buffs)) or '普通'
                line=f'体力约 {r.p.life:.0%}    {buffs}    {(monotonic()-now)*1000:.0f} ms'
                a=cv.resize(draw(f,r)[110:850,81:659],(325,416),interpolation=cv.INTER_AREA)
                try:self.updates.put_nowait((cv.cvtColor(a,cv.COLOR_BGR2RGB),line))
                except Full:pass
            self.stop.wait(max(0,.026-(monotonic()-now)))
