"""Exercise the real Tk controls with a temporary database and simulated owner."""
import tempfile, tkinter as tk
from unittest.mock import patch
from pathlib import Path
from family import Family,run

def walk(root,db):
    ui=Family(root,db)
    try:
        root.update_idletasks()
        assert str(ui.primary['state'])=='disabled'
        for box in root.winfo_children()[1].winfo_children():
            if isinstance(box,tk.Checkbutton): box.invoke()
        for step in ('Book','Demo','Refresh'):
            assert ui.primary['text'].startswith(step)
            ui.primary.invoke()
        pid=run(ui.db,'propose','DEMO-001','SANTA-100','SAT-1615')['id']
        run(ui.db,'apply',pid)
        ui.primary.invoke()
        review=run(ui.db,'prepare')['greeting']['review']
        run(ui.db,'release',review)
        ui.primary.invoke()
        assert ui.primary['text'].startswith('Play')
        with patch.object(ui,'act') as mock:
            ui.primary.invoke()
            mock.assert_called_once_with('play')
        print(run(ui.db,'status','SANTA-100'))
    finally:
        ui.db.close()
        root.destroy()

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk()
        root.withdraw()
        walk(root,Path(tmp)/'trial.sqlite')
