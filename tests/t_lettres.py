"""Plusieurs styles dans un même texte, sans fenêtre."""
GARDE = "Bonjour"
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import lettres as Y, units, source_text, text_noeuds, fx
def dress(o, w, **k): r = Y.dress(o, w, **k); fx.rebuild(o); return r
C, NK, T = bpy.context, bpy.ops.nemo_kit, units.T()
def texte(body, **k):
    compo(1920, 1080); NK.add_layer(kind="TEXT"); o = C.object; o.data.body = body
    for a, v in k.items(): setattr(o.data, a, v)
    C.view_layer.update(); return o
def lu(o):
    """Les morceaux du texte tels qu'ils se voient : [(couleur, x0, x1, y0, y1)] par lettre, de gauche à droite et de haut en bas"""
    me = bpy.data.meshes.new_from_object(o.evaluated_get(C.evaluated_depsgraph_get())); import collections
    P = np.array([v.co[:] for v in me.vertices]).reshape(-1, 3); K = me.attributes.get("ak_l0"); c = me.attributes.get("ak_lcoul")
    out = {}
    for i in range(len(P)): out.setdefault(K.data[i].value if K else 0, []).append(i)
    return {k: (tuple(round(v, 2) for v in c.data[I[0]].color) if c else None, *P[I].min(0)[:2].round(4), *P[I].max(0)[:2].round(4)) for k, I in out.items()}
w, h = lambda q: q[3] - q[1], lambda q: q[4] - q[2]

L_ = {"align_x": "LEFT", "align_y": "TOP_BASELINE"}
o = texte("Bonjour", **L_); n0 = lu(o); dress(o, [1], color=(1, 0, 0)); C.view_layer.update(); a = lu(o)
ok("la lettre 2 est rouge, les autres restent", a[1][0] == (1, 0, 0, 1) and a[0][0] == (0, 0, 0, 0) and len(a) == 7, a)
dress(o, [1], color=None); C.view_layer.update(); ok("rendre la couleur du calque enlève le style", not Y.on(o) and len(o.data.materials) == 1 and Y.MOD not in o.modifiers)
dress(o, [1], color=(1, 0, 0)); C.view_layer.update(); a = lu(o); dress(o, [1], size=200); C.view_layer.update(); b = lu(o)
ok("deux fois plus grande, posée sur la même ligne", abs(w(b[1]) / w(a[1]) - 2) < .01 and abs(h(b[1]) / h(a[1]) - 2) < .01 and abs(b[0][1] - a[0][1]) < 1e-3 and abs(b[1][2] - 2 * a[1][2]) < .01, (a[1], b[1])); d = [b[i][1] - a[i][1] for i in range(2, 7)]
ok("elle pousse les suivantes, toutes pareil", max(d) - min(d) < 1e-3 and d[0] > w(a[1]) * .9, d); ok("la couleur est gardée", b[1][0] == (1, 0, 0, 1) and len(Y.styles(o)) == 1, Y.styles(o))
for side, i in (("RIGHT", 6), ("CENTER", 0)):
    o = texte("Bonjour", align_x=side, align_y="TOP_BASELINE"); dress(o, [3], color=(0, 1, 0)); C.view_layer.update(); a = lu(o); dress(o, [3], size=180); C.view_layer.update(); b = lu(o)
    if i: ok("texte à droite : le bord droit reste", abs(b[6][3] - a[6][3]) < .02, (a[6], b[6]))
    else: ok("texte centré : le milieu reste", abs((b[0][1] + b[6][3]) - (a[0][1] + a[6][3])) < .02, (a[0], a[6], b[0], b[6]))
# lignes, espaces
o = texte("ab c\nde f", **L_); dress(o, [5], color=(0, 0, 1)); C.view_layer.update(); a = lu(o); k = [k for k, q in a.items() if q[0] == (0, 0, 1, 1)]
ok("la bonne lettre malgré l'espace et le retour à la ligne", k == [5] and abs(a[5][1] - a[0][1]) < .2 and a[5][2] < a[0][2] - .5, (k, a))
dress(o, [5], size=200); C.view_layer.update(); b = lu(o); ok("ligne aux lettres plus grandes : elle descend, la première ne bouge pas", b[8][2] < a[8][2] - .8 and abs(b[0][2] - a[0][2]) < 1e-3 and abs(b[1][1] - a[1][1]) < 1e-3, (a[8], b[8]))
# une autre police pour quelques lettres : chaque lettre à la place que sa police lui donne
F = bpy.data.fonts.load("/System/Library/Fonts/Supplemental/Courier New Bold.ttf") if sys.platform == "darwin" else o.data.font.copy()
def seul(body, font): q = texte(body, **L_); q.data.font = font; dress(q, [0], color=(1, 1, 1)); C.view_layer.update(); return lu(q)
o = texte("WiiW", **L_); base = o.data.font; dress(o, [1, 2], face=F); C.view_layer.update(); b = lu(o); c, g = seul("iiiW", F), seul("WiiW", base)
ok("autre police : la forme et la place de la sienne", abs(w(b[1]) - w(c[0])) < 1e-3 and abs((b[2][1] - b[1][1]) - (c[1][1] - c[0][1])) < .01 and abs(w(b[3]) - w(g[3])) < 1e-3 and abs(b[0][1] - g[0][1]) < 1e-3, (b, c, g)); ok("dans l'ordre", sorted(b) == [0, 1, 2, 3] and b[0][1] < b[1][1] < b[2][1] < b[3][1])
o = texte("Gras", **L_); o.data.font_bold = F; o.data.body_format[0].use_bold = True; dress(o, [2], color=(1, 0, 0)); C.view_layer.update(); b = lu(o); ok("le gras de Blender reste", abs(w(b[0]) - w(seul("Gras", F)[0])) < 1e-3, b[0])
# cadre et retour à la ligne automatique
o = texte("un deux trois quatre", **L_); o.data.text_boxes[0].width = 5; dress(o, [3], color=(1, 0, 0)); C.view_layer.update(); a = lu(o); dress(o, range(3, 7), size=130); C.view_layer.update(); b = lu(o); ok("dans un cadre : mêmes lignes, bonnes lettres", len({round(q[2]) for q in a.values()}) > 1 and [k for k, q in b.items() if abs(h(q) / h(a[k]) - 1.3) < .01] == [3, 4, 5, 6], b)
# avec un animateur, et un tracé
o = texte("Bonjour", **L_); dress(o, [2], color=(1, 0, 0), size=150); C.view_layer.update(); a = lu(o); T.pick(C, [o]); C.view_layer.objects.active = o; NK.animate_text(style=NK.animate_text.get_rna_type().properties["style"].enum_items[0].identifier); C.scene.frame_set(C.scene.frame_end); C.view_layer.update(); b = lu(o)
ok("un animateur s'ajoute, le style reste", len(o.modifiers) >= 4 and b[2][0] == (1, 0, 0, 1) and abs(h(b[2]) / h(a[2]) - 1) < .02, (b.get(2), a[2], [m.name for m in o.modifiers]))
# retaper le texte d'un coup, puis clés de texte source
ok("retapé au début : le style suit sa lettre", Y.carried("chat noir", [0] * 5 + [1] * 4, "un chat noir") == [0] * 8 + [1] * 4 and Y.carried("chat noir", [0] * 5 + [1] * 4, "chat gris") == [0] * 5 + [1] * 4 and Y.carried("ab", [1, 0], "") == [])
o = texte("chat noir", **L_); dress(o, range(5, 9), color=(1, 0, 0)); C.view_layer.update(); o.data.body = "un chat noir"; C.view_layer.update(); C.view_layer.update(); b = lu(o); ok("par le champ du volet : pareil", [k for k, q in b.items() if q[0] == (1, 0, 0, 1)] == [8, 9, 10, 11], ([f.material_index for f in o.data.body_format], b))
source_text.key(o, 1); C.scene.frame_set(10); o.data.body = "rien"; C.view_layer.update(); C.view_layer.update(); dress(o, [0], color=(1, 0, 0)); C.scene.frame_set(1); C.view_layer.update(); b = lu(o); C.scene.frame_set(10); C.view_layer.update(); c = lu(o)
rouges = lambda q: [k for k, v in q.items() if v[0] == (1, 0, 0, 1)]; ok("texte source animé : chaque texte garde ses styles", rouges(b) == [8, 9, 10, 11] and rouges(c) == [0], (rouges(b), rouges(c), o.data.body))
# copie, sauvegarde
p = os.path.join(OUT, "lettres.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); q = o.copy(); q.data = o.data.copy(); C.scene.collection.objects.link(q); dress(q, [0], color=(0, 1, 0)); C.view_layer.update(); ok("la copie a les siens", rouges(lu(o)) == [0] and lu(q)[0][0] == (0, 1, 0, 1))
bpy.ops.wm.open_mainfile(filepath=p); o = next(x for x in bpy.data.objects if Y.on(x)); ok("retrouvé à l'ouverture", len(Y.styles(o)) == 1 and rouges(lu(o)) == [0], (o.name, Y.styles(o)))
print("FIN")
