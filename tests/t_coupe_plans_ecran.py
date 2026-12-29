"""« Couper à chaque changement de plan » dans une compo : trois plans, trois morceaux mis bout à bout, à l'image près ; un seul Cmd+Z rend le calque entier"""
import shutil, subprocess, sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import coupe_plans as K
F, g = os.path.join(OUT, "trois_plans.mp4"), np.random.default_rng(3)
PLANS = [np.kron(g.integers(20, 235, (9, 16, 3)), np.ones((20, 20, 1))).astype(np.uint8) for _ in range(3)]
def film():
    p = subprocess.Popen([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "320x180", "-r", "25", "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", F], stdin=subprocess.PIPE)
    for i in range(30): p.stdin.write(np.roll(PLANS[(i >= 8) + (i >= 19)], 3 * i, 1).tobytes())
    p.stdin.close(); p.wait()
def commence():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=4, color=(0, 0, 0), mode="2D")
def videos(): return sorted((T.span_of(o, S()) for o in S().objects if o.type == "MESH" and K.image_node(o)), key=lambda q: q[0])
def importe():
    with vue(): bpy.ops.nemo_kit.import_footage(filepath=F, files=[{"name": "trois_plans.mp4"}], directory=OUT + "/")
    R["a"] = videos(); S().frame_set(5); bpy.ops.ed.undo_push(message="essai")
def coupe():
    with vue(): R["r"] = bpy.ops.nemo_kit.coupe_plans("INVOKE_DEFAULT")
def vu():
    a, v = R["a"][0], videos(); ok("un calque au départ", len(R["a"]) == 1, R["a"]); d = a[0]
    ok("trois morceaux, coupés à l'image près", [q[0] - d for q in v] == [0, 8, 19] and v[-1][1] == a[1], (a, v)); ok("bout à bout", all(abs(y[0] - x[1]) <= 1 for x, y in zip(v, v[1:])), v)
    ok("tous choisis, la tête de lecture n'a pas bougé", len(bpy.context.selected_objects) == 3 and S().frame_current == 5, (len(bpy.context.selected_objects), S().frame_current))
def defait():
    with vue(): bpy.ops.ed.undo()
def rendu(): ok("un seul retour en arrière", videos() == R["a"], videos())
deroule([esc, film, commence, importe, rien, coupe, quand(lambda: not K._etat, 3, 1500), rien, vu, shot("coupe_plans"), defait, rien, rendu])
