"""Le curseur de frappe : après la dernière lettre visible, il clignote, suit le texte retapé, agrandi, tourné. Mesuré sur les lettres, puis à l'image"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import curseur_frappe as K, fx, fx_pile, reperes, text_prets as tp, text_range as tr
from bl_ext.user_default.nemo_kit.text_lu import SPEC
compo(960, 540); C, T = bpy.context, reperes.T()
def neuf(body="MOT", **v):
    for o in [o for o in sc.objects if o.type == "FONT"]: bpy.data.objects.remove(o)
    sc.frame_set(1); bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body = body; o.data.size = 1; o.data.align_x = "LEFT"; C.view_layer.update()
    i = fx.add(C, o, K.KIND); regle(o, i, rythme=0, **v); return o, i
def regle(o, i, **v):
    for k, z in v.items(): o[fx.prop(i, k)] = z if k == "couleur" else float(z)
    fx.rebuild(o); C.view_layer.update()
def anime(o, **v):
    i = fx.add(C, o, "texte"); tp.set_use(o, i, v)
    for a, z in v.items(): fx.set_param(o, i, SPEC[a], z)
    fx.save(o, fx_pile.stack(o)); return i
def boites(o, f=None):
    """{lettre: (x0, x1, y0, y1)} ; le curseur est la dernière, sous le numéro qui suit celui du texte"""
    if f is not None: sc.frame_set(f)
    C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); n = np.array([d.value for d in me.attributes["ak_l0"].data]); P = np.array([v.co[:2] for v in me.vertices]); r = {}
    for i in sorted(set(n)): r[int(i)] = (*np.stack([P[n == i].min(0), P[n == i].max(0)]).T.ravel(),)
    e.to_mesh_clear(); return r
proche = lambda a, b, t=.002: abs(a - b) < t
o, i = neuf("MOT"); B = boites(o); c = B[3]; ok("une barre après la dernière lettre", len(B) == 4 and .02 < c[0] - B[2][1] < .12 and proche(c[1] - c[0], .07) and proche(c[3] - c[2], 1) and c[2] < B[0][2] and c[3] > B[0][3], B)
ok("les lettres n'ont pas bougé", all(abs(a - b) < 1e-5 for k in range(3) for a, b in zip(B[k], boites((regle(o, i, opacite=100), o)[1])[k])))
j = anime(o, t_opacite=0); X = []
for d in (0, 34, 67, 100): fx.set_param(o, j, SPEC["t_debut"], d); X.append(boites(o)[3][0])
ok("il avance d'une lettre à la fois, et attend devant la première", X == sorted(X) and proche(X[0], B[0][0], .12) and B[0][1] < X[1] < B[1][0] + .06 and B[1][1] < X[2] < B[2][0] + .06 and proche(X[3], c[0]), (X, B))
o, i = neuf("A B"); j = anime(o, t_opacite=0); a = [boites((fx.set_param(o, j, SPEC["t_debut"], d), o)[1])[3][0] for d in (34, 67)]; ok("une espace le fait avancer aussi", a[1] - a[0] > .15, a)
o, i = neuf("AB\nCD"); B = boites(o); ok("à la ligne : au bout de la dernière", B[max(B)][3] < B[0][2] + .3 and B[max(B)][0] > B[4][1], B); o.data.body = "AB\nCDEFG"; C.view_layer.update(); D = boites(o); ok("texte retapé : il suit", D[max(D)][0] > B[max(B)][0] + 1)
o.data.size = 2; fx_pile.stack(o); C.view_layer.update(); tr.follow(o); D = boites(o); d = D[max(D)]; ok("texte agrandi : il grandit", proche(d[3] - d[2], 2) and proche(d[1] - d[0], .14), d)
o, i = neuf("MOT", forme=1); d = boites(o)[3]; b = boites(o)[0]; ok("trait du dessous", proche(d[1] - d[0], .5) and proche(d[3] - d[2], .07) and d[3] < b[2], d)
regle(o, i, forme=2, haut=80); d = boites(o)[3]; ok("bloc", proche(d[1] - d[0], .5) and proche(d[3] - d[2], .8), d)
o, i = neuf("MOT"); anime(o, t_rot=90); d = boites(o)[3]; ok("une lettre tournée emmène son curseur", d[1] - d[0] > .9 and d[3] - d[2] < .1, d)
# clignote : une demi-période allumé, une demi-période éteint, à 25 images par seconde
o, i = neuf("MOT"); regle(o, i, rythme=1); V = [len(boites(o, f)) == 4 for f in range(0, 50)]; ok("clignote une fois par seconde", V[:12] == [True] * 12 and not any(V[13:24]) and V[25:37] == [True] * 12 and not any(V[38:49]), V); regle(o, i, rythme=0); ok("à zéro : toujours là", all(len(boites(o, f)) == 4 for f in (5, 18, 30)))
# à l'image : la couleur du texte, puis la sienne
o.location.x = -2; sc.frame_set(1); d = boites(o)[3]; u = lambda q: (int(480 + (o.location.x + (d[0] + d[1]) / 2) * 100), int(270 + (o.location.y + (d[2] + d[3]) / 2) * 100)); a = rendu("blanc")(*u(d)); regle(o, i, part=100, couleur=(1, 0, 0, 1)); b = rendu("rouge")(*u(d)); ok("de la couleur du texte, ou de la sienne", min(a[:3]) > 245 and b[0] > 200 and max(b[1:3]) < 60, (a, b))
fx.save(o, []); ok("retiré : plus rien de lui", not [m.name for m in o.modifiers if m.name in (K.NAME, K.MESURE)]); bpy.ops.nemo_kit.add_layer(kind="RECT"); ok("pas sur une forme", not fx_pile.fits(C.object, K.KIND))
# l'animation prête
o, i = neuf("MOTION"); fx.save(o, []); bpy.ops.nemo_kit.animate_text(style="CARET"); ok("prête en un clic : l'animateur et le curseur", sorted(k for _i, k, _o in fx_pile.stack(o)) == ["frappe", "texte"] and len(T.curves_of(o)) == 1)
