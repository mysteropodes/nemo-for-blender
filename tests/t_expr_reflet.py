"""Sans fenêtre : un calque qui en suit un autre par une expression, dans une compo posée ailleurs. Il y est juste aussi, sans jamais ouvrir l'autre compo : après chaque changement, au rendu, projet relu."""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
import commun
from commun import *
from bl_ext.user_default.nemo_kit import comp, comp_layer as CL, comp_lien, comp_lu, expose, expose_habit, exprs, expr_commandes, folders, fx, units
from bl_ext.user_default.nemo_kit.reperes import ROT
T = units.T(); C = bpy.context; D = bpy.data; O = D.objects
def va(s): C.window.scene = s; commun.sc = s
def neuve(nom, w=480, h=270):
    s = D.scenes.new(nom); comp.setup(s, w, h, 25, 2, (0, 0, 0), "2D", 1); s.eevee.taa_render_samples = 8; va(s); s.frame_set(10); return s
def lay(k, nom, x=0, y=0, s=.2, color=(1, 1, 1)):
    bpy.ops.nemo_kit.add_layer(kind=k, color=color); o = C.object; o.name = nom; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; C.view_layer.update(); return o
def pose(ou, s): va(ou); ou.frame_set(1); k = CL.place(C, s); ou.frame_set(10); accorde(ou); return k
def accorde(*L):
    # comme le font la veille et les viewers : la compo ouverte d'abord, puis celle où elle est posée, restée fermée
    C.view_layer.update()
    for s in L: CL.settle(s); s.view_layers[0].update(); s.view_layers[0].update()
def dans(k, nom): return next(x for x in CL.every(CL.scan(next(s for s in D.scenes if k.name in s.objects), k)) if comp_lien.title(x) == nom)
def vu(o, s=None):
    vl = (s or next(s for s in D.scenes if o.name in s.objects)).view_layers[0]; e = o.evaluated_get(vl.depsgraph); q = e.location + e.delta_location; return round(q.x, 3), round(q.y, 3), round(e.rotation_euler.z, 3)
def egal(q, a, b): ok(q, a == b, (a, b))
A = C.scene; compo(480, 270); A.name = "Logo"; A.frame_set(10); a = lay("RECT", "Carré", -1, 0); b = lay("ELLIPSE", "Rond", color=(1, 0, 0), s=.1)
B = neuve("Film", 640, 360); k = pose(B, A); va(A)
E = lambda o, p, t: ok("expression : " + t[:40], not expr_commandes.put(o, p, t), exprs.rec(o, p))
E(b, "location", 'thisComp.layer("Carré").transform.position + [100, 50]'); accorde(A, B); egal("posé : juste dès le départ", vu(dans(k, "Rond")), vu(b))
for i in range(3): a.location.x += .5; accorde(A, B); egal(f"changement {i + 1} : juste sans ouvrir l'autre compo", vu(dans(k, "Rond")), vu(b)); ok("et il a bougé", abs(vu(b)[0] - (a.location.x + 1)) < .002, vu(b))
ok("l'expression du reflet n'est pas en erreur", not exprs.rec(dans(k, "Rond"), "location").get("err"), exprs.rec(dans(k, "Rond"), "location"))
ok("au repos, plus rien à accorder", not CL.owed(B))
def rouge(nom):
    T.refresh_visibility(B); im = B.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; B.render.filepath = os.path.join(OUT, nom + ".png"); bpy.ops.render.render(write_still=True, scene=B.name)
    import numpy as np; i = D.images.load(B.render.filepath, check_existing=False); w, h = i.size; q = np.array(i.pixels[:], "f4").reshape(h, w, 4); D.images.remove(i); y, x = np.nonzero((q[:, :, 0] > .5) & (q[:, :, 1] < .3)); return (float(x.mean()) - w / 2, float(y.mean()) - h / 2) if len(x) else None
def au_rendu(nom): q = rouge(nom); v = vu(O["Rond"]); ok(nom + " : le rendu le montre à sa place", q and abs(q[0] - v[0] * 100) < 2 and abs(q[1] - v[1] * 100) < 2, (q, v))
a.location.x -= .8; C.view_layer.update(); au_rendu("rendu")
f = os.path.join(OUT, "reflet.blend"); bpy.ops.wm.save_as_mainfile(filepath=f); bpy.ops.wm.open_mainfile(filepath=f)
C, D = bpy.context, bpy.data; O = D.objects; T = units.T(); A, B = D.scenes["Logo"], D.scenes["Film"]; a, b = O["Carré"], O["Rond"]; k = next(iter(comp_lu.uses(B))); accorde(A, B); egal("projet relu", vu(dans(k, "Rond"), B), vu(b, A)); au_rendu("rendu relu")
a.location.y = .4; accorde(A, B); egal("projet relu, puis changé", vu(dans(k, "Rond")), vu(b)); va(B); accorde(B); egal("sa compo ouverte", vu(dans(k, "Rond")), vu(b))
m = dans(k, "Carré"); m.location.x = -.7; m.update_tag(); accorde(B); C.view_layer.update(); accorde(B); ok("changé depuis l'autre compo : l'original et les reflets suivent", abs(a.location.x + .7) < 1e-5 and abs(vu(dans(k, "Rond"))[0] - .3) < .002, (a.location.x, vu(dans(k, "Rond"))))
A.view_layers[0].update(); A.view_layers[0].update(); egal("et l'original de même", vu(b, A), vu(dans(k, "Rond")))
# un numéro de calque, un tremblement, la place dans la compo : comme chez lui, pas comme là où il est posé
va(A); n = next(i for i, o in enumerate(T.layers(C)) if o == a) + 1; E(b, ROT, f"thisComp.layer({n}).transform.position[0] + thisComp.width + wiggle(3, 40)"); accorde(A, B); accorde(A, B)
for f in (2, 20): B.frame_set(f); A.frame_set(round(k["ak_image"])); accorde(A, B); egal(f"numéro, largeur et tremblement, image {f}", vu(dans(k, "Rond"), B), vu(b, A))
# deux étages
Z = neuve("Bande", 640, 360); z = pose(Z, B); va(A); a.location.x = .25; accorde(A, B, Z); egal("posé dans une compo posée", vu(dans(z, "Rond"), Z)[:2], vu(b, A)[:2])
# un exemplaire qui a son propre réglage : le suiveur y suit son voisin à lui
va(A); e, _w = expose.add(A, [(a, "location", 0)], ""); accorde(A, B); va(B); q = CL.place(C, A); accorde(B); expose_habit.give(q, e, 40.0); accorde(B); C.view_layer.update(); accorde(B)
m = dans(q, "Carré"); ok("exemplaire réglé : le carré est ailleurs", abs(m.location.x - (.4 - 2.4)) < .01, m.location.x); ok("et son suiveur le suit", abs(vu(dans(q, "Rond"))[0] - m.location.x - 1) < .002, (vu(dans(q, "Rond")), m.location.x)); egal("l'autre exemplaire suit toujours l'original", vu(dans(k, "Rond"))[:2], vu(b, A)[:2])
va(A); accorde(A, B); b = O["Rond"]; E(b, "location", 'thisComp.layer("Carré").transform.position - [100, 0]'); accorde(A, B); accorde(B); ok("expression réécrite : les deux exemplaires", abs(vu(dans(k, "Rond"))[0] - a.location.x + 1) < .002 and abs(vu(dans(q, "Rond"))[0] - dans(q, "Carré").location.x + 1) < .002, (vu(dans(k, "Rond")), vu(dans(q, "Rond"))))
exprs.remove(b, "location"); accorde(A, B); accorde(B); ok("expression enlevée : plus rien ne les lie", not exprs.on(dans(k, "Rond"), "location") and vu(dans(k, "Rond"))[:2] == vu(b, A)[:2], (vu(dans(k, "Rond")), vu(b, A)))
print("FINI")
