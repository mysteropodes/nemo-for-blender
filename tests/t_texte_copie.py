"""Un texte en police variable, ou aux lettres animées, que l'on copie : la copie a sa propre couleur, et l'original garde la sienne"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import aplats, axes, comps, fx, press, text_noeuds, text_prets, units
C, D, N, T = bpy.context, bpy.data, bpy.ops.nemo_kit, units.T()
F = D.fonts.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "police_variable.ttf"))


def texte(sorte):
    N.add_layer(kind="TEXT"); o = C.object; o.data.body = "III"
    if sorte == "variable": o.data.font = F; axes.regle(o, ["wght"]); fx.rebuild(o)
    else: text_prets.animate(C, o, "SHAKE")
    couleur(o, (0, 0, 1)); return o


def couleur(o, c): aplats.color_source(o).outputs[0].default_value = (*c, 1); C.view_layer.update()


def a_elle(o):
    L = [q.value for m in o.modifiers if m.type == "NODES" for k, q in text_noeuds.inputs(m).items() if k == "Matière"]
    return bool(L) and all(m == o.material_slots[0].material for m in L)


def vus(nom):
    """Combien de points rouges, combien de bleus"""
    rendu(nom, 5); i = D.images.load(f"{OUT}/{nom}.png", check_existing=False); p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); D.images.remove(i); p = p.reshape(-1, 4)
    return int((p[:, 0] > p[:, 2] + .3).sum()), int((p[:, 2] > p[:, 0] + .3).sum())


for sorte in ("variable", "lettres"):
    for geste in ("dupliquer", "coller"):
        compo(480, 270, (0, 0, 0)); o = texte(sorte); T.pick(C, [o]); C.view_layer.objects.active = o
        if geste == "dupliquer": N.duplicate()
        else: press.copy(C); press.paste(C)
        n = next(x for x in C.scene.objects if x.type == "FONT" and x != o); n.location.y += .8; o.location.y -= .8; couleur(n, (1, 0, 0)); r, b = vus(f"tc_{sorte}_{geste}")
        ok(f"{sorte}, {geste} : chacun sa couleur", a_elle(n) and a_elle(o) and r > 50 and b > 50, (a_elle(n), a_elle(o), r, b))
    compo(480, 270, (0, 0, 0)); o = texte(sorte); s = comps.twin(C, C.scene); n = next(x for x in s.objects if x.type == "FONT")
    ok(f"{sorte}, compo dupliquée : chacun sa couleur", n != o and a_elle(n) and a_elle(o) and n.material_slots[0].material != o.material_slots[0].material, (a_elle(n), a_elle(o))); C.window.scene = sc
print("FIN")
