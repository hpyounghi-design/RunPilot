import ctypes as c
import sys
from pathlib import Path
import desktop as win
from session import Session,Empty
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageTk

NAVY='#10253b';TEAL='#007963';TEXT='#163048';MUTED='#4e6375';BG='#eef3f6'
HERE=Path(__file__).resolve().parent

class Panel:
    def __init__(self,root):
        self.root=root;self.s=None;self.keys=set()
        root.title('跑酷助手  ·  RunPilot 1.0')
        root.configure(bg=BG)
        root.resizable(False,False)
        root.iconbitmap(str(HERE/'pilot.ico'))
        self.zoom=min(root.winfo_screenheight()/820,root.winfo_screenwidth()/1050,max(.86,root.winfo_fpixels('1i')/96))
        z=self.z
        head=tk.Frame(root,bg=NAVY);head.pack(fill='x')
        self.label(head,'跑酷助手',21,'white',True).pack(side='left',padx=z(20),pady=z(15))
        self.label(head,'RUNPILOT    /    1.0',11,'#88e0cf',True).pack(side='right',padx=z(20))
        main=tk.Frame(root,bg=BG);main.pack(padx=z(16),pady=z(16))
        panel=tk.Frame(main,bg='white',width=z(344),height=z(493))
        panel.grid(row=0,column=0,sticky='ns');panel.pack_propagate(False)
        card=tk.Frame(panel,bg='white');card.pack(fill='both',expand=True,padx=z(18),pady=z(16))
        self.label(card,'路线偏好',14,TEXT,True).pack(anchor='w')
        style=ttk.Style()
        style.configure('TCombobox',padding=z(6))
        self.choice=ttk.Combobox(card,values=('综合高分','体力优先','加速优先'),font=self.font(15),state='readonly')
        self.choice.current(0);self.choice.pack(fill='x',pady=z(8))
        root.option_add('*TCombobox*Listbox.font',self.font(15))
        row=tk.Frame(card,bg='white');row.pack(fill='x',pady=(z(6),0))
        self.label(row,'横移增益',14,TEXT,True).pack(side='left')
        self.amount=self.label(row,'1.00',14,TEAL,True);self.amount.pack(side='right')
        self.gain=tk.Scale(card,from_=.55,to=1.6,resolution=.05,showvalue=False,orient='horizontal',bg='white',
                           highlightthickness=0,bd=0,troughcolor='#d3ece7',width=z(12),sliderlength=z(21),
                           command=lambda n:self.amount.config(text=f'{float(n):.2f}'))
        self.gain.set(1.0);self.gain.pack(fill='x',pady=z(5))
        self.label(card,'横移过头就调高，移动不够就调低。',13,MUTED).pack(anchor='w',pady=(0,z(16)))
        self.auto=self.btn(card,'准备自动跑酷     F9',lambda:self.start(True),TEAL,'white')
        self.read=self.btn(card,'仅观察     F7',lambda:self.start(False),'#e2efef',NAVY)
        self.btn(card,'停止并释放鼠标     F10',self.stop,'#fbe9e9','#9f2938')
        self.label(card,'操作提示',14,TEXT,True).pack(anchor='w',pady=(z(13),z(6)))
        self.label(card,'手动开始比赛，游戏保持在前台。\n接管后请松开鼠标，避免遮挡赛道。\n按 F10、Esc 或鼠标右键可停止。',14,MUTED).pack(anchor='w')
        right=tk.Frame(main,bg=NAVY);right.grid(row=0,column=1,padx=(z(14),0),sticky='ns')
        self.size=(z(325),z(416))
        self.pic=tk.Label(right,bg=NAVY,bd=0);self.pic.pack()
        self.standby()
        self.detail=self.label(right,'绿色 道具     红色 危险     青色 方向',13,'#c9e8eb')
        self.detail.pack(expand=True,pady=z(7))
        self.title=self.label(root,'已停止   ·   请选择自动跑酷或仅观察',15,TEAL,True)
        self.title.pack(anchor='w',padx=z(20),pady=(0,z(16)))
        root.protocol('WM_DELETE_WINDOW',self.quit)
        root.after(20,self.poll)
    def font(self,n,b=False):return ('Microsoft YaHei UI',-self.z(n),'bold' if b else 'normal')
    def z(self,n):return round(n*self.zoom)
    def label(self,parent,txt,size,fg,b=False):
        return tk.Label(parent,text=txt,font=self.font(size,b),fg=fg,bg=parent['bg'],anchor='w',justify='left',bd=0)
    def btn(self,host,txt,cmd,bg,fg):
        b=tk.Button(host,text=txt,font=self.font(15,True),bg=bg,fg=fg,relief='flat',cursor='hand2',pady=self.z(8),
                    activebackground='#c7e3e1',activeforeground=TEXT,bd=0,command=cmd)
        b.pack(fill='x',pady=self.z(4))
        return b
    def setpic(self,im):
        self.photo=ImageTk.PhotoImage(im.resize(self.size,Image.Resampling.BILINEAR))
        self.pic.configure(image=self.photo)
    def standby(self):
        self.setpic(Image.open(HERE/'sample.jpg'))
    def start(self,auto):
        if self.s:return
        self.s=Session(auto,self.choice.current(),self.gain.get())
        self.detail.config(text='等待实时画面')
        self.standby()
        for w in (self.choice,self.gain,self.auto,self.read):w.configure(state='disabled')
        self.s.start()
    def stop(self):
        if self.s:self.s.cancel()
    def quit(self):
        self.stop();self.root.destroy()
    def poll(self):
        current={k for k in (0x76,0x78,0x79,27) if win.held(k)}
        pressed=current-self.keys;self.keys=current
        if current&{0x79,27}:self.stop()
        elif 0x78 in pressed:self.start(True)
        elif 0x76 in pressed:self.start(False)
        if self.s:
            s=self.s
            try:
                a,line=s.updates.get_nowait()
                self.setpic(Image.fromarray(a));self.detail.config(text=line)
            except Empty:pass
            self.title.config(text=('自动  ·  ' if s.auto else '观察  ·  ')+s.status)
            if s.stop.is_set() and not s.thread.is_alive():
                self.title.config(text='已停止  ·  '+s.reason[:39])
                self.detail.config(text='已停止    /    画面不再更新')
                self.s=None;self.choice.configure(state='readonly')
                for w in (self.gain,self.auto,self.read):w.configure(state='normal')
        self.root.after(28,self.poll)

if __name__=='__main__':
    dll=c.WinDLL('kernel32',use_last_error=True)
    dll.CreateMutexW.restype=c.c_void_p
    handle=dll.CreateMutexW(None,False,'Local\\LastWarRunPilot1')
    if c.get_last_error()==183:
        win.u.MessageBoxW(None,'助手已打开，请在任务栏切回原窗口。','跑酷助手',64)
        sys.exit()
    root=tk.Tk()
    panel=Panel(root)
    if '--self-test' in sys.argv:
        root.update()
        assert panel.s is None and panel.choice.current()==0
        assert panel.auto.winfo_ismapped() and panel.read.winfo_ismapped()
        from pathlib import Path
        import tempfile
        Path(tempfile.gettempdir(),'runpilot-app-test.txt').write_text(f'OK {root.winfo_width()}x{root.winfo_height()} {panel.gain.get()}')
        root.after(80,panel.quit)
    try:root.mainloop()
    finally:panel.stop()
