# Une compo posée « par sa caméra » : ce qu'on voit dans la vue est ce qu'on rend, à l'arrêt comme après un changement d'image
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import apercu_image, apercu_moteur, comp, comp_layer as cl, film_vue, filmed, folders, fx, precomp, units
T = units.T(); K = {}; D = bpy.data
def fond():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=960, height=540, fps=25, seconds=2, color=(.05, .06, .08), mode="2D")
    S().eevee.taa_render_samples = S().eevee.taa_samples = 16; ajoute("SOLID", color=(.1, .15, .3)); K["A"] = S()
    s = D.scenes.new("Volume"); comp.setup(s, 960, 540, 25, 2, (0, 0, 0), "2D", 1); s.eevee.taa_render_samples = s.eevee.taa_samples = 16; import bmesh; b = bmesh.new(); bmesh.ops.create_cube(b, size=2); me = D.meshes.new("Cube"); b.to_mesh(me); b.free(); o = D.objects.new("Cube", me); s.collection.objects.link(o)
    m = D.materials.new("Rouge"); next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (.8, .1, .05, 1); me.materials.append(m); l = D.lights.new("Lampe", "SUN"); l.energy = 3; q = D.objects.new("Lampe", l); q.rotation_euler = (.6, .4, 0); s.collection.objects.link(q)
    c = s.camera; c.data.type = "PERSP"; c.data.lens = 40; c.location = (0, -7, 3); c.rotation_euler = (1.17, 0, .3); c.location.x = -1.5; c.keyframe_insert("location", frame=1); c.location.x = 2.5; c.keyframe_insert("location", frame=50)
def pose():
    with vue(): K["k"] = cl.place(bpy.context, D.scenes["Volume"])
    T.ensure_opacity(K["k"]); folders.settle(S()); layers.sync_stack(S()); cl.settle(S()); print("DIT filmée", filmed.on(K["k"]))
def image(f): return lambda: S().frame_set(f)
def opaque(v):
    def f(): K["k"]["ak_opacite"] = float(v); K["k"].update_tag(); cl.settle(S())
    return f
def penche(): K["k"].rotation_euler.y = .7; K["k"].scale = (.7, .7, 1); K["k"].update_tag(); W().view_layer.update()
def teinte():
    with vue(): fx.add(bpy.context, K["k"], "invert")
    K["k"].update_tag(); folders.settle(S())
def garde(filmee):
    """L'aperçu garde aussi une compo filmée (ses images : t_apercu_film), mais jamais par le moteur 2D, qui ne sait pas la filmer"""
    def f(): at = apercu_image.permis(S()); m = apercu_moteur.permis(S()); ok("l'aperçu en mémoire garde la compo, " + ("filmée, et c'est Blender qui la calcule" if filmee else "sans sa caméra"), bool(at) and not (filmee and m), (at, m))
    return f
def eteint(): K["k"].ak_par_camera = False
def allume(): K["k"].ak_par_camera = True
def temps():
    t = time.perf_counter(); n = 0
    for f in range(1, 25):
        S().frame_set(f); bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1); n += 1
    print("DIT images par seconde, filmée", round(n / (time.perf_counter() - t), 1), flush=True)
import time
def fine():
    """L'image filmée se fait vite, un échantillon et des ombres à peine posées, puis finement. La seconde vient d'un minuteur, qui attend que l'essai rende la main"""
    A("VIEW_3D").tag_redraw(); return film_vue._look.get("fine") and not film_vue._look.get("stale")
E = []
for n, f in (("film_un", image(1)), ("film_trente", image(30)), ("film_demi", opaque(50)), ("film_penche", penche), ("film_inverse", teinte)): E += [f, rien, rien, rien, rien, quand(fine, 3, 240), rien, rien, lambda n=n: compare(n, 45), shot(n + "_vu")]      # les arêtes sont un peu plus douces : l’image filmée est posée, pas dessinée à la taille exacte de la vue
def taille(k):
    def f(): K["k"].rotation_euler.y = 0; K["k"].scale = (k, k, 1); K["k"].update_tag(); W().view_layer.update()
    return f
def petit(k):
    """Réduite, une image se lit dans ses versions réduites : si le kit ne les refait pas, la compo filmée pâlit à 50 % et disparaît à 20 %"""
    def f():
        v, x = vu()[0], rendu("petit")[0]; J, I = np.nonzero(np.abs(x - x[3, 3]).max(2) > .1); m = (J.min() + J.max()) // 2, (I.min() + I.max()) // 2; ok(f"compo filmée à {round(k * 100)} % : la vue a la couleur du rendu", len(I) > 50 and float(np.abs(v[m] - x[m]).max()) < .07, ((v[m] * 255).round().tolist(), (x[m] * 255).round().tolist(), len(I)))
    return f
def entier():
    """Éteinte puis rallumée en étant réduite, elle gardait le rognage à son cadre : le cube perdait ses faces avant et arrière, dans la vue et au rendu"""
    x = rendu("entier")[0]; n = int((np.abs(x - x[3, 3]).max(2) > .1).sum()); R.setdefault("faces", []).append(n); len(R["faces"]) == 2 and ok("éteinte puis rallumée : l'image est la même", R["faces"][0] > 500 and abs(R["faces"][1] / R["faces"][0] - 1) < .02, R["faces"])
def nette(): K["k"]["ak_opacite"] = 100.0; K["k"].update_tag(); cl.settle(S())
P = [nette] + [g for k in (.5, .35, .2, .1) for g in (taille(k), rien, rien, quand(fine, 3, 240), rien, rien, petit(k))]
DEBUT = [fond, rien, cadre, pose, rien, rien]          # PARTIE=1 : tel qu'il se rend ; PARTIE=2 : éteint, rallumé, réduit. Ensemble, trop long sans carte graphique
L1 = [*E, garde(True), eteint, rien, rien, garde(False), shot("film_eteint_vu"), allume, rien, rien, shot("film_rallume_vu"), temps]
L2 = [image(24), rien, rien, taille(.35), rien, rien, entier, eteint, rien, rien, rien, allume, rien, rien, rien, entier, *P]
Q = os.environ.get("PARTIE"); lance([*DEBUT, *(L1 if Q != "2" else []), *(L2 if Q != "1" else [])], .25)
