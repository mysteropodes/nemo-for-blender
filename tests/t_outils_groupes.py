"""Barre d'outils par familles : un clic prend l'outil montré, clic long et clic droit ouvrent la famille, le bouton garde le dernier outil, le raccourci fait le tour"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import canvas, toolbar, tools
Y = {"SELECT": 75, "VIEW": 106, "ZOOM": 137, "CAMERA": 171, "SHAPE": 267, "PEN": 329, "PAINT": 394, "PUPPET": 425}        # hauteurs des boutons, fenêtre de 1100, échelle 1
P = lambda k, d=0: (338, W().height - Y[k] * bpy.context.preferences.system.ui_scale + d)
def outil():
    with vue(): return tools.current(bpy.context)
def v(n, k): return lambda: ok(n, outil() == k, outil())
def bouton(k): return lambda: (ev(*P(k, 3)), clic(*P(k)))
def tient(k): return [lambda: ev(*P(k, 3)), lambda: ev(*P(k)), lambda: ev(*P(k), "LEFTMOUSE", "PRESS"), *[rien] * 7]
def ligne_menu(k, i):
    """Glisser jusqu'à la i-ème ligne et relâcher, d'un seul geste"""
    def va(d, *a): x, y = P(k); return lambda: ev(x + d, y + 4 - 20 * bpy.context.preferences.system.ui_scale * i, *a)
    return [va(60), va(64), va(64, "LEFTMOUSE", "RELEASE"), rien, rien]
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        bpy.ops.nemo_kit.add_layer(kind="RECT")
    n = sum(map(len, toolbar.BAR)); ok("barre Motion : douze boutons", n == 12, n); n = sum(map(len, toolbar.BAR_2D)); ok("barre Animation 2D : onze boutons", n == 11, n)
    L = {q for part in toolbar.BAR + toolbar.BAR_2D for k in part for q in (toolbar.FAMILY[k][1] if k in toolbar.FAMILY else (k,))}; ok("aucun outil perdu", L >= set(tools.TOOLS) - ({"TURN"} if not canvas.READY else set()), set(tools.TOOLS) - L)
def select():
    with vue(): bpy.ops.nemo_kit.tool(tool="SELECT")
def compte(): R["n"] = 0; f = toolbar.rows; toolbar.rows = lambda l, c, k: (R.update(n=R["n"] + 1, k=k), f(l, c, k))[1]
def droit(k): return [lambda: ev(*P(k, 3)), lambda: ev(*P(k)), lambda: clic(*P(k), "RIGHTMOUSE"), rien, rien, rien]
def tour(k, L, titre):
    def f():
        with vue():
            bpy.ops.nemo_kit.tool(tool="SELECT"); vu = []
            for _ in range(len(L) + 1): bpy.ops.nemo_kit.tool(tool=k); vu.append(tools.current(bpy.context))
            i = L.index(vu[0]) if vu[0] in L else 0; ok(f"{titre} : la touche {k} fait le tour", vu == [L[(i + j) % len(L)] for j in range(len(L) + 1)], vu); bpy.ops.nemo_kit.tool(tool="SELECT")
    return f
def tours():
    with vue(): bpy.ops.object.select_all(action="DESELECT")
    for k, L, t in (("H", tools.VIEWS, "vue"), ("C", tools.CAMERA, "caméra"), ("Q", tools.SHAPES, "formes"), ("G", ("PEN", "POINTS", "FEATHER"), "plume"), ("P", ("PUPPET", "SHAPPER"), "marionnette"), ("B", ("BRUSH", "ERASER"), "peinture sans image")): tour(k, L, t)()
def deux(): 
    with vue(): bpy.ops.nemo_kit.mode2d(on=True)
Q = [esc, debut, rien, shot("motion"), bouton("PUPPET"), rien, rien, v("un clic : Coin de marionnette", "PUPPET"), select, rien, *tient("PUPPET"), shot("clic_long"), *ligne_menu("PUPPET", 1), v("clic long, relâché sur la deuxième ligne : Shapper", "SHAPPER"), shot("shapper"),
     select, rien, rien, bouton("PUPPET"), rien, rien, v("le bouton a gardé Shapper : un seul clic le reprend", "SHAPPER"), select, rien, bouton("CAMERA"), rien, rien, v("caméra : un clic", "ORBIT"), *tient("CAMERA"), *ligne_menu("CAMERA", 2), v("caméra : Avancer au clic long", "DOLLY"),
     compte, *droit("PAINT"), lambda: ok("clic droit : la famille s'ouvre", R["n"] > 0 and R["k"] == "PAINT", R.get("k")), shot("clic_droit"), esc, rien, bouton("PEN"), rien, rien, v("plume : un clic", "PEN"), select, tours, rien, shot("apres"), deux, rien, rien, rien, shot("deux_d")]
if canvas.READY: Q[-6:-6] = [*tient("VIEW"), *ligne_menu("VIEW", 1), v("Tourner la vue, dans la famille de la Main", "TURN"), select]
deroule(Q)
