"""Un modèle 3D dans l'aperçu : notre moteur 3D donne l'image de Blender, derrière et devant les calques, sans rien laisser de changé. Ce qu'il ne sait pas faire, et ses pannes, vont à Blender"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
import modeles_essai as E
from bl_ext.user_default.nemo_kit import apercu_moteur as AM, apercu_modele3d as AMO, modele3d, modele3d_copie
F = [0, 6, 12]
def etat():
    """Tout ce que lire un modèle pourrait laisser derrière soi"""
    s, D = S(), bpy.data; M = [(o.name, o.hide_viewport, o.hide_render, o.data.name if o.data else "", [(m.name, m.show_viewport, m.show_render) for m in o.modifiers]) for o in D.objects]
    return M, s.frame_current, [len(q) for q in (D.objects, D.scenes, D.collections, D.meshes, D.materials, D.images)], [c.name for c in D.collections if c.hide_viewport]
def monte():
    AG.reglages().apercu = True; AG.REPOS = 1e9; E.plie(OUT); E.objets(OUT); compo(960, 540, 24, 30, mode="3D"); s = S()
    fond = ajoute("SOLID", "Derriere"); devant = ajoute("SOLID", "Devant"); layers.set_3d(s, [fond, devant], True, True); C["larg"] = larg = fond.dimensions.x
    fond.location.z, fond.scale = -.2 * larg, (.6, .5, 1); devant.location, devant.scale = (-.2 * larg, 0, .2 * larg), (.1, .5, 1)
    a, _ = modele3d.ajoute(bpy.context, OUT + "/plie.glb"); b, _ = modele3d.ajoute(bpy.context, OUT + "/objets.glb"); b.location.x += .25 * larg; b.scale *= .5; C.update(a=a.name, b=b.name); bpy.ops.ed.undo_push(message="monte")
    C["la"] = AMO.bibliotheque() is not None; s.render.preview_pixel_size = "1"; recadre(); print("INFO moteur 3D", AMO.bibliotheque(), flush=True)
def neuf():
    s = S(); ok("les images ont leur propre nom quand le moteur 3D est là", AM.nom(s).endswith(AMO.NOM) == C["la"], AM.nom(s))
    if C["la"]: AM.seance(s, True); AM._compo(s); AM.ferme()
def ouvert(): return not C["la"] or AMO.pret(S()) and any(m is not None for m in AM._moteurs.values()) or AM._la["panne"] or AMO._la["panne"]
def compte(): f = AM.prend; C["par"] = []; AM.prend = lambda *a: (lambda t: (C["par"].append(t is not None), t)[1])(f(*a)); ok("le témoin est rangé", not os.path.exists(AMO._temoin()))
def remplit():
    prises(F[:1]); C["par"] = []; a = etat(); t = time.perf_counter(); C["moteur"] = prises(F); print("INFO TEMPS", round((time.perf_counter() - t) * 1000 / len(F)), "ms par image, ouverture comprise", flush=True); b = etat()
    ok("les images viennent du moteur", not C["la"] or C["par"] == [True] * len(F), (AM.raison(S()), C["par"], AM._la["panne"], AMO._la["panne"])); ok("le projet est comme avant", a == b, [q for x, y in zip(a, b) if x != y for q in ([p for p in zip(x, y) if p[0] != p[1]][:3] if type(x) is list else (x, y))])
def gardees():
    """Lire les modèles ne fait pas douter de ce qui est déjà gardé"""
    k = carte(); n = remplis(F=F); ok("les images gardées restent bonnes", n and bonnes(AG.plan(S())) == n and carte() == k, (bonnes(AG.plan(S())), n))
def compare():
    """Les mêmes images par Blender. Les bords et le grain d'un reflet diffèrent un peu ; une pièce absente, mal placée ou d'une autre couleur ressort"""
    AG.reglages().apercu_moteur = False; C["par"] = []; b = prises(F, 8); ok("éteint, Blender dessine", b and not any(C["par"])); AG.reglages().apercu_moteur = True
    for f in F:
        g, v = C["moteur"][f], b[f]; garde_image(f"moteur_{f}", g); garde_image(f"blender_{f}", v); d = np.abs(g - v).max(2); net = float(np.abs(flou((g - v) / 255, 9)).max() * 255)
        ok(f"image {f} : celle de Blender", d.mean() < 4 and net < 40 and (d > 32).mean() < .02, ("moyen", round(float(d.mean()), 2), "lissé", round(net, 1), "> 32 :", round(float((d > 32).mean() * 100), 2), "%"))
    ok("le personnage bouge", np.abs(b[0] - b[12]).max() > 60)
def verre():
    """Une matière que le moteur ne connaît pas : toute la compo va à Blender, et y revient quand la matière redevient simple"""
    if not C["la"]: return
    m = next(s.material for s in bpy.data.objects[C["b"]].material_slots if s.material and s.material.node_tree); p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Transmission Weight"]
    p.default_value = 1; calme(); C["par"] = []; q = prises(F[:1], 1); ok("du verre reste à Blender", q and C["par"] == [False], (C["par"], AM.raison(S()))); ok("et le kit sait pourquoi", AM.raison(S()), (AM.permis(S()), AM._la, AMO._la))
    p.default_value = 0; calme(); C["par"] = []; prises(F[:1], 1); ok("sans verre, le moteur reprend", C["par"] == [True], (C["par"], AM.raison(S())))
def copie():
    if not C["la"]: return
    o = bpy.data.objects[C["a"]]; o.location.x -= .1 * C["larg"]; o.hide_render = o.hide_viewport = True; calme(); C["par"] = []; q = prises(F[:1], 1); ok("un modèle caché n'est plus là", C["par"] == [True] and np.abs(q[0] - C["moteur"][0]).max() > 60, C["par"]); o.hide_render = o.hide_viewport = False; calme()
def panne():
    """Un défaut du moteur 3D ne coûte pas le moteur 2D aux autres compos"""
    if not C["la"]: return
    from bl_ext.user_default.nemo_kit import modele3d_moteur as MM
    import traceback
    f, t = MM.Modeles.avance, traceback.print_exc; MM.Modeles.avance = lambda *a: 1 / 0; traceback.print_exc = lambda *a: None; C["par"] = []; q = prises(F[:1], 1); MM.Modeles.avance, traceback.print_exc = f, t
    ok("en panne, Blender dessine", q and C["par"] == [False], C["par"]); ok("le moteur 3D s'arrête, le 2D reste", not AMO.permis() and AM.permis(S()) and AM.nom(S()) == AM.NOM, AM.nom(S())); AG.reglages().apercu_moteur = False; AG.reglages().apercu_moteur = True; ok("le réglage le rallume", AMO.permis())
def tombe():
    if not C["la"]: return
    p = AMO._temoin(2 ** 22 + 7); open(p, "w", encoding="utf-8").write(AMO._version()); AMO._la["panne"] = None; ok("un moteur 3D qui a fait tomber Blender ne se rouvre pas", not AMO.permis() and AM.permis(S())); AMO.rallume(); ok("sauf si on le redemande", AMO.permis() and not os.path.exists(p))
fin = [rien] * 2
lance([monte, *fin, neuf, quand(ouvert, 1, 60), compte, calme, remplit, gardees, calme, gardees, compare, *fin, quand(ouvert, 1, 60), verre, copie, panne, tombe, *fin], .15)
