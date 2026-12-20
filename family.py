"""Local family view. No network, owner controls or payment integration."""
import sqlite3, sys, tkinter as tk
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'skills'/'santa-desk'))
from desk import run, CLIP, check_audio

PINE='#113f35'
PAPER='#fffaf0'
RED='#a42b39'

class Family:
    def __init__(self,root,path):
        self.root=root
        root.title("Santa Desk  /  Family preview")
        root.configure(bg=PINE)
        root.geometry("650x540")
        self.db=sqlite3.connect(path)
        self.db.row_factory=sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        if not self.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchone():
            run(self.db,"start")
        self.draw()

    def act(self,action):
        if action=='play':
            check_audio()
            if sys.platform=='win32':
                import winsound
                winsound.PlaySound(str(CLIP),winsound.SND_FILENAME|winsound.SND_ASYNC)
            else:
                import subprocess
                subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(CLIP)])
            return
        if action!='refresh':
            run(self.db,action)
        self.draw()

    def draw(self):
        for w in self.root.winfo_children(): w.destroy()
        tk.Label(self.root,text="S A N T A   D E S K     /     FAMILY PREVIEW",fg='#ffdfa1',bg=PINE,font=('Segoe UI',12,'bold')).pack(pady=19)
        f=tk.Frame(self.root,bg=PAPER,padx=25,pady=15)
        f.pack(fill='both',expand=True,padx=30)
        def line(text,size=13,bold=False):
            tk.Label(f,text=text,fg=PINE,bg=PAPER,font=('Segoe UI',size,'bold' if bold else 'normal'),wraplength=505).pack(pady=5)
        def button(label,key):
            self.primary=tk.Button(f,text=label,bg=RED,fg='white',font=('Segoe UI',13,'bold'),padx=18,pady=8,command=lambda:self.act(key))
            self.primary.pack(pady=14)
        if not self.db.execute("SELECT 1 FROM booking WHERE id='SANTA-100'").fetchone():
            line("A visit with Santa",25,True)
            line("Choose a visit and an included message for Riley.")
            self.vars=[]
            for label in ("Monday, Dec 14  /  4:30 PM ET","Christmas Eve greeting  /  Included"):
                v=tk.IntVar()
                self.vars.append(v)
                tk.Checkbutton(f,text=label,variable=v,bg=PAPER,fg=PINE,font=('Segoe UI',14),command=self.enable).pack(anchor='w',padx=30,pady=9)
            button("Book with $25 demo credit","book")
            self.enable()
        else:
            b=run(self.db,'status','SANTA-100')
            g=b['greeting']
            ready=g['state']=='delivered'
            past='past' in b['time']
            line("Santa has a message!" if ready else "Your visit with Santa",24,True)
            line("SANTA-100    /    "+b['time'],14,True)
            line("$25 prepaid credit     •     $0 due")
            line(g['theme']+" for Riley  /  Included",14,True)
            if past:
                line("We missed Monday. Could we come Saturday at 4:15 and get a greeting we can play before Christmas Eve?")
            elif ready: line("Your recording is ready.")
            elif b['revision']==2: line("Your new visit is confirmed. Santa is recording.")
            else: line("You're booked. Keep this number for any changes.")
            if ready: button("Play Riley's greeting","play")
            elif b['revision']==1 and not past: button("Demo: Later that week","later")
            else: button("Refresh booking","refresh")
        tk.Label(self.root,text="Fictional family   /   No real charges or emails",fg='white',bg=PINE,font=('Segoe UI',11)).pack(pady=15)

    def enable(self):
        self.primary.configure(state='normal' if all(v.get() for v in self.vars) else 'disabled')

if __name__=='__main__':
    root=tk.Tk()
    view=Family(root,sys.argv[1] if len(sys.argv)>1 else 'family.sqlite')
    root.mainloop()
    view.db.close()
