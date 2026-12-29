"""Les nouveautés de la 0.8.5 les unes sur les autres : un dessin au crayon dupliqué, un trait de crayon envoyé ailleurs, un tracé tiré par un nul et suivi par des copies,
une compo jouée en boucle qui porte un texte composé, un camembert et des effets neufs, avec une police par copie. Puis le même projet rendu sans l'extension"""
import os, subprocess, sys; sys.path.insert(0, os.environ["AK_TESTS"])
import types, numpy as np
import commun
from commun import *
from bl_ext.user_default.nemo_kit import anim2d, bucket, brosse_texture as tx, brosse_trait as bt, brosses as br, cloneur_table as table, comp, comp_layer as cl, expose as ex, expose_habit as eh, folders, fx, layers, paint, pen_points, reperes, temps_lecture, traits_calque as tc, traits_pose as tp, units
from bl_ext.user_default.nemo_kit.style import FONT
T, C, D, O = units.T(), bpy.context, bpy.data, bpy.ops.nemo_kit
def va(s): C.window.scene = s; commun.sc = s
def tri(): s = C.scene; folders.settle(s); layers.sync_stack(s); cl.settle(s); T.refresh_visibility(s); C.view_layer.update()
def choisir(o): T.pick(C, [o]); C.view_layer.objects.active = o; C.view_layer.update()
def pose(genre, nom, x=0, y=0, e=.3, c=(1, .7, .1)): O.add_layer("EXEC_DEFAULT", kind=genre, color=c); o = C.object; o.name, o.scale, o.location = nom, (e, e, 1), (x, y, 0); choisir(o); return o
def effet(o, k, **v):
    choisir(o); O.fx_add(kind=k); i = next(i for i, q, _ in reversed(fx.stack(o)) if q == k)
    for q in v: fx.set_param(o, i, next(p for p in fx.FX[k][3] if p[0] == q), v[q])
    C.view_layer.update(); return i
def copies(o): C.view_layer.update(); return [n.matrix_world.translation.copy() for n in C.evaluated_depsgraph_get().object_instances if n.is_instance and n.parent and n.parent.original == o]
def trait(o, Q, nom, r=14, col=(0, 0, 0)):
    s = C.scene; home = tp.plane(o, s)[1]; k = abs(o.matrix_world.to_2x2().determinant()) ** .5; d = bucket.shown(o.data.layers[0], 1); i = len(d.strokes)
    g = types.SimpleNamespace(P=list(Q), F=[1.0] * len(Q), H=list(np.arange(len(Q)) * .01), r=r / tp.PX / k, wide=tp.PX * k, home=home, kind="BRUSH", closed=False)
    t = br.start(types.SimpleNamespace(color=col, strength=1.0)); t.b, t.seed, t.color = bt.modele(nom), 7, col; t.write(d, i, g, True); anim2d.touch(o); C.view_layer.update()
def image(nom, f=1): rendu(nom, f); return lu(nom)
def lu(nom):
    i = D.images.load(os.path.join(OUT, nom + ".png"), check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), "f4"); i.pixels.foreach_get(a); return np.round(a.reshape(i.size[1], i.size[0], 4) * 255)
def encre(a): return int((a[..., :3].min(-1) < 200).sum())
br.pick(br._word("Encre")); BARRE = np.c_[np.linspace(180, 300, 90), np.full(90, 135.0)]

# un crayon dupliqué
compo(480, 270, (1, 1, 1)); A = C.scene; A.view_settings.view_transform = "Standard"; o = paint.new_layer(C); C.view_layer.update(); trait(o, BARRE, "Crayon de rough"); un = image("un"); ok("le crayon est posé avec sa matière", o[paint.ENCRE] == tx.CROISE and encre(un) > 300, encre(un))
i = effet(o, "cloneur", dispo=0, n=3, x=0, y=80, centre=0, ech=100); trois = image("trois"); bande = [encre(trois[a:b]) for a, b in ((0, 95), (95, 175), (175, 270))]; ok("trois copies du trait de crayon, chacune avec son grain", min(bande) > .6 * encre(un), (bande, encre(un)))
choisir(o); O.fx_edit(do="REMOVE", i=i); ok("duplicateur enlevé : le dessin d'avant", np.abs(image("un_bis") - un).max() < 3)
# le même trait envoyé sur un calque qui n'avait que de l'encre
b = paint.new_layer(C); C.view_layer.update(); trait(b, BARRE - (0, 80), "Encre", 6); avant, sorte = image("envoi_avant"), b.get(paint.ENCRE); n = tc.send(A, o, b, 1, "CHOSEN"); C.view_layer.update(); apres = image("envoi_apres")
ok("le calque qui reçoit un crayon apprend à le montrer", n == 1 and sorte != tx.CROISE and b[paint.ENCRE] == tx.CROISE, (n, sorte, b.get(paint.ENCRE))); ok("et l'image ne change pas", (np.abs(apres - avant).max(-1) > 40).mean() < .002, float((np.abs(apres - avant).max(-1) > 40).mean()))
# un nul tire un tracé, des copies le suivent
compo(480, 270); A = C.scene; r = pose("RECT", "Route", e=.5); O.nuls(how="DRIVE", all=True); N = sorted(C.selected_objects, key=lambda q: q.name); p = pose("ELLIPSE", "Pion", e=.05); effet(p, "cloneur", dispo=5, trace=r, n=12, ech=100); P = copies(p); N[2].location.x += .5; N[2].location.y += .4; Q = copies(p)
ok("le nul bouge un point : les copies suivent le nouveau tracé", len(N) == 4 and len(P) == len(Q) == 12 and max((x - y).length for x, y in zip(P, Q)) > .1, max((x - y).length for x, y in zip(P, Q)))
effet(p, "trame", taille=3); effet(r, "boil", quantite=8); a, z = image("route1", 1), image("route9", 9); ok("effets neufs par-dessus : ça se rend et le tracé tremble", a[..., :3].max() > 100 and np.abs(a - z).max() > 60)
# une compo qui a tout, jouée en boucle, avec une police par copie
B = D.scenes.new("Carte"); comp.setup(B, 480, 270, 25, 1, (0, 0, 0), "2D", 1); va(B); B.eevee.taa_render_samples = 8
t = pose("TEXT", "Titre", 0, .6, .6, (1, 1, 1)); t.data.body = "NEMO"; O.animate_text(style="SPRING", by="0", out="IN"); g = pose("ELLIPSE", "Jauge", -1, -.4, .25); k = effet(g, "camembert", ouvre=5); g.keyframe_insert(fx.path(k, "ouvre"), frame=1); fx.set_param(g, k, next(q for q in fx.FX["camembert"][3] if q[0] == "ouvre"), 95.0); g.keyframe_insert(fx.path(k, "ouvre"), frame=20)
q = pose("RECT", "Fond de grille", 1, -.4, .25, (.2, .6, 1)); effet(q, "tramage", taille=4); effet(q, "cloneur", dispo=1, n=2, rangs=2, x=500, pas_y=500, ech=40); tri(); seule = image("carte", 10)
e, non = ex.add(B, [(t, ex.POL, None)], "Police"); va(A); [D.objects.remove(x) for x in (r, p, *N)]; A.frame_end = 100; K = [cl.place(C, B) for _ in range(2)]; tri()
for m in K: m.ak_joue_mode = "1"
tri(); ok("la police s'expose sur un texte composé", not non and e.genre == "POL", non); ok("les deux copies jouent en boucle", [round(temps_lecture.image(m, 34, A)) for m in K] == [10, 10], [temps_lecture.image(m, 34, A) for m in K])
K[1].location.x = 60; C.view_layer.update(); tri(); boucle = image("boucle", 34); K[1].location.x = 0; ok("deuxième tour : la même image que la compo", (np.abs(boucle - seule).max(-1) > 6).mean() < .002, float((np.abs(boucle - seule).max(-1) > 6).mean()))
eh.give(K[-1], e, D.fonts.load(FONT, check_existing=True)); K[0].location.x -= 30; C.view_layer.update(); tri(); autre = image("police", 34); ok("une copie change de police, l'animation reste", np.abs(autre - seule).max() > 60 and [round(temps_lecture.image(m, 34, A)) for m in K] == [10, 10])
f = os.path.join(OUT, "reunion.blend"); bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", *__import__("carte").pareille(), f, "--python-expr", f"import bpy;s=bpy.context.scene;s.frame_set(34);s.render.filepath={os.path.join(OUT, 'nu.png')!r};bpy.ops.render.render(write_still=True)"], capture_output=True, timeout=300)
nu = lu("nu"); ok("sans l'extension : la même image", (np.abs(nu - autre).max(-1) > 6).mean() < .001, float(np.abs(nu - autre).max()))
# en 3D par un modèle ou par le cube : le calque garde son rang, ses copies et ses nuls aussi
compo(480, 270); A = C.scene; bas = pose("RECT", "Fond", e=.9); haut = pose("ELLIPSE", "Bille", e=.1); i = effet(haut, "cloneur", n=2); tri()
modele = next(n for n, m in table.MODELS.items() if m.get("espace")); O.cloneur_model(i=i, name=modele); tri(); devant = lambda a, b: a.matrix_world.translation.z > b.matrix_world.translation.z
ok("un modèle en 3D laisse le calque devant l'autre", reperes.range_3d(haut) and devant(haut, bas), (haut.get("ak_3d"), haut.matrix_world.translation.z, bas.matrix_world.translation.z))
choisir(bas); O.layer_3d(); tri(); O.nuls(how="DRIVE", all=True); N = [q for q in C.selected_objects if q.type == "EMPTY"]; tri()
ok("les nuls d'un tracé passé en 3D partent d'une profondeur nulle", len(N) == 4 and all(abs(q.location.z) < 1e-5 for q in N), [q.location.z for q in N]); ok("et le tracé reste derrière", devant(haut, bas))
br.pick(br.PLAIN)
print("FIN")
