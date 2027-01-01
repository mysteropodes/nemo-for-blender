"""Les calques qu'une lampe éclaire, dans l'aperçu : notre moteur donne l'image de Blender, ombres, contours, dégradés, fondus et calques penchés compris. Ce qu'il ne sait pas faire va à Blender"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import apercu_moteur as AM, apercu_modele3d as AMO, eclairage, lampes
F = [0, 12]
def monte():
    AG.reglages().apercu = True; AG.REPOS = 1e9; compo(960, 540, 24, 30, mode="3D"); s = S()
    L = [ajoute("SOLID", "Fond", color=(.015, .05, .12)), ajoute("RECT", "Carte", -2.5, .5, .3, color=(.9, .3, .1)), ajoute("GRADIENT", "Dégradé", 3, -2, .3, color=(.1, .7, .9)), ajoute("TEXT", "Titre", 1, 2, 1, color=(.9, .9, .8)), ajoute("ELLIPSE", "Rond", 4, 1, .3, color=(.05, .2, .08))]
    layers.set_3d(s, L, True, True); C["noms"] = [o.name for o in L]
    for o, z in zip(L, (-1, 1, .6, .3, 1.5)): o.location.z = z
    effet(L[1], "stroke"); effet(L[3], "shadow"); opa(L[4], (0, 60)); L[2].active_material.ak_mode = "SCREEN"
    l, _ = lampes.ajoute(s, "SPOT"); l.data.color = (1, .9, .7); x = l.location.x; bouge(l, "location", (0, l.location.copy()), (12, (-x, l.location.y, l.location.z)))
    l["ak_intensite"] = 70.0; l.keyframe_insert('["ak_intensite"]', frame=0); l["ak_intensite"] = 190.0; l.keyframe_insert('["ak_intensite"]', frame=12); C["lampe"] = l.name
    C["la"] = AMO.bibliotheque() is not None; s.render.preview_pixel_size = "1"; recadre(); ok("les calques sont éclairés", all(eclairage.est(o) for o in L)); print("INFO moteur 3D", AMO.bibliotheque(), flush=True)
def neuf():
    if C["la"]: AM.seance(S(), True); AM._compo(S()); AM.ferme()
def ouvert(): return not C["la"] or AMO.pret(S()) and any(m is not None for m in AM._moteurs.values()) or AM._la["panne"] or AMO._la["panne"]
def compte(): f = AM.prend; C["par"] = []; AM.prend = lambda *a: (lambda t: (C["par"].append(t is not None), t)[1])(f(*a))
def pareil(nom):
    def f():
        C["par"] = []; a = prises(F); ok(f"{nom} : les images viennent du moteur", not C["la"] or C["par"] == [True] * len(F), (AM.raison(S()), C["par"], AM._la["panne"], AMO._la["panne"]))
        AG.reglages().apercu_moteur = False; C["par"] = []; b = prises(F, 8); ok(f"{nom} : éteint, Blender dessine", b and not any(C["par"])); AG.reglages().apercu_moteur = True
        for k in F:
            garde_image(f"{nom}_moteur_{k}", a[k]); garde_image(f"{nom}_blender_{k}", b[k]); d = np.abs(a[k] - b[k]).max(2); net = float(np.abs(flou((a[k] - b[k]) / 255, 9)).max() * 255)
            ok(f"{nom}, image {k} : celle de Blender", d.mean() < 2.5 and net < 40 and (d > 32).mean() < .01, ("moyen", round(float(d.mean()), 2), "lissé", round(net, 1), "> 32 :", round(float((d > 32).mean() * 100), 2), "%"))
        C[nom] = a
    return f
def eteinte():
    """Sans lampe, il reste l'ambiance : un quart de la couleur"""
    if not C["la"]: return
    l = bpy.data.objects[C["lampe"]]; l.hide_render = l.hide_viewport = True; calme(); C["par"] = []; a = prises(F[:1]); ok("la lampe éteinte assombrit tout", C["par"] == [True] and a[0].mean() < C["face"][0].mean() - 8, (C["par"], a[0].mean(), C["face"][0].mean(), AM.raison(S()))); l.hide_render = l.hide_viewport = False; calme()
def penche():
    bpy.data.objects[C["noms"][2]].active_material.ak_mode = "NORMAL"
    for n, r in zip(C["noms"][1:4], ((.3, .5, 0), (-.5, .2, .3), (0, -.4, .1))): bpy.data.objects[n].rotation_euler = r
    calme()
def refuse():
    """Une lueur ne reçoit pas la lumière de son calque, et un calque plus clair que le blanc se fond autrement : Blender les dessine"""
    if not C["la"]: return
    l = bpy.data.objects[C["lampe"]]; l.animation_data_clear(); c = bpy.data.objects[C["noms"][1]]; c["ak_opacite"] = 60.0; c.update_tag(); l["ak_intensite"] = 1500.0; l.update_tag(); calme(); C["par"] = []; q = prises(F[:1], 1); ok("à moitié effacé et trop éclairé : à Blender", q and C["par"] == [False] and "effacé" in AM.raison(S()), (C["par"], AM.raison(S()))); l["ak_intensite"], c["ak_opacite"] = 70.0, 100.0; l.update_tag(); c.update_tag(); calme(); C["par"] = []; prises(F[:1], 1); ok("et le moteur reprend", C["par"] == [True], (C["par"], AM.raison(S())))
    effet(bpy.data.objects[C["noms"][1]], "glow"); calme(); C["par"] = []; q = prises(F[:1], 1); ok("une lueur sur un calque éclairé reste à Blender", q and C["par"] == [False] and AM.raison(S()), (C["par"], AM.raison(S())))
fin = [rien] * 2
lance([monte, *fin, neuf, quand(ouvert, 1, 60), compte, calme, pareil("face"), *fin, quand(ouvert, 1, 60), eteinte, penche, *fin, quand(ouvert, 1, 60), pareil("penche"), *fin, quand(ouvert, 1, 60), refuse, *fin], .15)
