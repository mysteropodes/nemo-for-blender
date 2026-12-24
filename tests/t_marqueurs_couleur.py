"""Marqueurs de couleur : la couleur vit dans le marqueur, se copie avec lui, s'enregistre, et un ancien projet n'en a pas"""
import os
import sys
import bpy
sys.path.insert(0, os.environ["R"] + "/tests")
from commun import OUT, compo, ok
from bl_ext.user_default.nemo_kit import marques as Q, tl_data

C, NK = bpy.context, bpy.ops.nemo_kit
proche = lambda a, b: a is not None and all(abs(x - y) < 1e-3 for x, y in zip(a, b))
M = lambda: C.scene.timeline_markers
vus = lambda: {m.frame: (m.name, Q.tint(C.scene, m)) for m in M()}


def choisis(*F):
    for m in M():
        m.select = m.frame in F


compo()
sc = C.scene
for f in (10, 20):
    NK.marker(frame=f)
M()[1].name = "Refrain"
ok("un marqueur neuf n'a pas de couleur", all(Q.tint(C.scene, m) is None for m in M()))
choisis(10, 20)
NK.marker_tint(index=3)
ok("la même palette que les calques, sur tous les choisis", all(proche(Q.tint(C.scene, m), tl_data.tint(3)) for m in M()), vus())
choisis(20)
NK.marker_color(color=(.2, .4, .6))
ok("une couleur libre, sur lui seul", proche(vus()[20][1], (.2, .4, .6)) and proche(vus()[10][1], tl_data.tint(3)), vus())
choisis(10, 20)
NK.marker_copy()
sc.frame_set(30)
NK.marker_paste()
v = vus()
ok("copiés avec leur couleur et leur écart", proche(v[30][1], tl_data.tint(3)) and proche(v[40][1], (.2, .4, .6)), v)
ok("un nom d'usine suit l'image, un nom écrit reçoit un numéro", v[30][0] == "F_30" and v[40][0] == "Refrain 2", v)
ok("les collés sont choisis, pas les autres", [m.frame for m in Q.picked(sc)] == [30, 40])
NK.marker_tint(index=-1)
ok("Aucune : la couleur s'enlève", vus()[30][1] is None and vus()[10][1] is not None)
NK.marker_drop()
ok("supprimer les choisis", sorted(vus()) == [10, 20], vus())
M()[0].frame += 5
ok("déplacé, il garde sa couleur", proche(vus()[15][1], tl_data.tint(3)), vus())
NK.marker_name("EXEC_DEFAULT", marker=vus()[20][0], new_name="Pont")
ok("renommé, il garde sa couleur", vus()[20][0] == "Pont" and proche(vus()[20][1], (.2, .4, .6)), vus())
NK.marker(frame=50)
choisis(50)
NK.marker_tint(index=1)
NK.marker_drop()
NK.marker(frame=50)
ok("un nouveau marqueur n'hérite pas d'un supprimé du même nom", vus()[50] == ("F_50", None), vus())
m = M().new("Pont", frame=60)
Q.give(C.scene, m, (1, 0, 0))
ok("deux marqueurs du même nom gardent chacun leur couleur", proche(vus()[20][1], (.2, .4, .6)) and proche(vus()[60][1], (1, 0, 0)), vus())
p = os.path.join(OUT, "marqueurs.blend")
bpy.ops.wm.save_as_mainfile(filepath=p)
bpy.ops.wm.open_mainfile(filepath=p)
ok("le projet rouvert les retrouve", proche(vus()[20][1], (.2, .4, .6)) and proche(vus()[15][1], tl_data.tint(3)), vus())
bpy.ops.scene.new(type="FULL_COPY")
ok("une copie de la compo aussi", proche(vus()[20][1], (.2, .4, .6)), vus())
