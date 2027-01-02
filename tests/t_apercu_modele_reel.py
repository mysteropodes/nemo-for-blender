"""Un modèle détaillé, au rendu réaliste, dans l'aperçu : relief, métal, rugosité et couleurs en images, lampe, ombres et image d'ambiance. Nos moteurs donnent l'image de Blender, devant et derrière les calques.
MODELE=<fichier.glb> le remplace par un autre, IMAGES=0,12 choisit les images"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
import modeles_essai as E
from bl_ext.user_default.nemo_kit import ambiance, apercu_moteur as AM, apercu_modele3d as AMO, lampes, modele3d
F = [int(q) for q in (os.environ.get("IMAGES") or "0,12").split(",")]; AUTRE = os.environ.get("MODELE"); GROS = not logiciel()
def monte():
    AG.reglages().apercu = True; AG.REPOS = 1e9; f = AUTRE or E.detaille(OUT, 8 if GROS else 6); compo(1280, 720, 24, 30, mode="3D"); s = S()
    fond = ajoute("SOLID", "Derriere", color=(.05, .12, .3)); devant = ajoute("TEXT", "Devant"); layers.set_3d(s, [fond, devant], True, True); larg = fond.dimensions.x
    fond.location.z = -.4 * larg; fond.scale = (1.2, 1.2, 1); devant.location.z = .25 * larg; devant.location.y = -.12 * larg; devant.scale *= .6
    o, _ = modele3d.ajoute(bpy.context, f); C["o"] = o.name; x = o.rotation_euler.copy()
    for i, a in ((0, -.5), (24, .9)): o.rotation_euler = x; o.rotation_euler.y += a; o.keyframe_insert("rotation_euler", frame=i)
    ambiance.prete(bpy.context, "studio"); l, _ = lampes.ajoute(s, "SPOT"); l["ak_intensite"] = 150.0
    C["la"] = AMO.bibliotheque() is not None; s.render.preview_pixel_size = "1"; recadre(); W().view_layer.update()
    dg = W().view_layer.depsgraph; print("INFO triangles", sum(len(i.object.data.loop_triangles) or len(i.object.data.polygons) * 2 for i in dg.object_instances if i.object.type == "MESH" and i.is_instance or i.object.original.name.startswith("Statue")), "moteur 3D", AMO.bibliotheque(), flush=True)
def neuf():
    if C["la"]: s = S(); AM.seance(s, True); AM._compo(s); AM.ferme()
def ouvert(): return not C["la"] or AMO.pret(S()) and any(m is not None for m in AM._moteurs.values()) or AM._la["panne"] or AMO._la["panne"]
def compare():
    f = AM.prend; C["par"] = []; AM.prend = lambda *a: (lambda t: (C["par"].append(t is not None), t)[1])(f(*a))
    t = time.perf_counter(); g = prises(F); t = time.perf_counter() - t; ok("les images viennent du moteur", not C["la"] or C["par"] == [True] * len(F), (AM.raison(S()), C["par"], AM._la["panne"], AMO._la["panne"]))
    s = S(); q = AI.permis(s); N = 10 if GROS else 2
    with AI.ailleurs(s, q[0]):
        AI.prend(s, q[0], 1, 16); u = time.perf_counter()
        for i in range(2, 2 + N): AI.prend(s, q[0], i, 16)
        u = (time.perf_counter() - u) / N
    AG.reglages().apercu_moteur = False; v = time.perf_counter(); b = prises(F, 8 if logiciel() else 64); v = time.perf_counter() - v
    print("INFO TEMPS", round(u * 1000), "ms par image, une fois ouvert ; ouverture", round((t - len(F) * u) * 1000), "; Blender, fini", round(v * 1000 / len(F)), flush=True)
    for i in F:
        # de petits reflets d'un métal brillant au relief marqué n'ont pas la même forme que dans EEVEE : c'est là que l'écart lissé monte
        d = np.abs(g[i] - b[i]).max(2); net = float(np.abs(flou((g[i] - b[i]) / 255, 9)).max() * 255); garde_image(f"moteur_{i}", g[i]); garde_image(f"blender_{i}", b[i])
        ok(f"image {i} : celle de Blender", d.mean() < 4 and net < 75 and (d > 32).mean() < .03, ("moyen", round(float(d.mean()), 2), "lissé", round(net, 1), "> 32 :", round(float((d > 32).mean() * 100), 2), "%"))
    ok("il tourne", np.abs(b[F[0]] - b[F[-1]]).max() > 60)
lance([monte, rien, rien, neuf, quand(ouvert, 1, 120), calme, compare, rien], .15)
