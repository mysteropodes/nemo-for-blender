"""Un script .jsx lancé alors que rien n'a encore chargé le moteur JavaScript : son fil et le nôtre le demandent en même temps"""
import os, sys, tempfile, threading; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import js
f = os.path.join(tempfile.mkdtemp(), "premier.jsx"); open(f, "w").write('app.project.items.addComp("Premier", 640, 360, 1, 2, 25);')
js._lib = None
try: r = bpy.ops.nemo_kit.script_run(path=f)
except RuntimeError as e: r = str(e).strip().splitlines()[-1]
ok("le tout premier script marche", r == {"FINISHED"} and "Premier" in bpy.data.scenes, r)
js._lib = None; vus = []; L = [threading.Thread(target=lambda: vus.append(js.lib())) for _ in range(8)]; [t.start() for t in L]; [t.join() for t in L]
ok("huit fils à la fois : tous ont le même moteur", len(vus) == 8 and all(v and v is vus[0] for v in vus), vus)
print("FIN")
