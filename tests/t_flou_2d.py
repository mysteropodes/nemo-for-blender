"""Une image floue par le moteur 2D et par Blender : même largeur, mêmes bords ; ce qui se verrait reste à Blender"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import footage, fx_pile, moteur_2d, rendu_2d
O, C = bpy.ops.nemo_kit, bpy.context
L_, H_ = 640, 360
# Ce que Blender donne sur la carte d'un Mac M4 et sur la simulation Mesa à LLVM 22, 60 points de la ligne 300 : la carte choisit elle-même la réduction de l'image à lire,
# et les vieilles simulations s'y étalent davantage que les vraies cartes. Le moteur est jugé sur ces nombres partout, et sur Blender lui-même là où Blender les donne aussi
VRAIE = {
    6: [0] * 38 + [2, 54, 222, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255],
    12: [0] * 37 + [6, 36, 112, 208, 248, 254, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255],
    20: [0] * 34 + [1, 2, 17, 43, 84, 142, 200, 236, 250, 254, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255],
    40: [0] * 28 + [1, 1, 3, 8, 15, 23, 36, 55, 77, 103, 133, 164, 193, 216, 232, 242, 247, 250, 252, 253, 253, 253, 253, 254, 253, 253, 254, 253, 253, 254, 254, 253],
    60: [1] * 15 + [2, 2, 2, 1, 1, 2, 2, 3, 2, 3, 4, 6, 9, 13, 17, 25, 35, 45, 57, 71, 87, 105, 124, 145, 165, 183, 200, 213, 223, 229, 235, 238, 239, 241, 242, 242, 243, 243, 243, 244, 243, 243, 244, 244, 244],
    90: [3] * 1 + [4, 5, 5, 5, 6, 7, 6, 8, 8, 9, 8, 9, 9, 10, 11, 12, 10, 11, 13, 14, 14, 19, 18, 22, 27, 31, 35, 41, 48, 55, 65, 74, 84, 95, 107, 119, 131, 144, 156, 167, 178, 188, 196, 201, 207, 211, 214, 216, 219, 219, 221, 221, 222, 223, 223, 223, 224, 224, 224],
}


def fichier(nom, trou=False):
    a = np.zeros((H_, L_, 4), np.float32); a[..., 3] = 1; a[:, L_ // 2:, :3] = 1; a[120:140] = (1, .1, 0, 1)
    if trou: a[:, :160] = 0
    i = bpy.data.images.new(nom, L_, H_, alpha=True); i.pixels.foreach_set(a.ravel()); i.filepath_raw, i.file_format = os.path.join(OUT, nom + ".png"), "PNG"; i.save()
    return i.filepath_raw


def pose(nom, **k):
    n = set(bpy.data.objects); footage.add_image(C, fichier(nom, **k)); o = (set(bpy.data.objects) - n).pop()
    C.view_layer.objects.active = o; o.select_set(True); O.fx_add("EXEC_DEFAULT", kind="blur"); return o, fx_pile.prop(fx_pile.stack(o)[0][0], "rayon")


def exporte(nom, moteur):
    p = os.path.join(OUT, nom + "_" + moteur); O.export("EXEC_DEFAULT", filepath=p, kind="PNG", image="PNG8", moteur=moteur)
    i = bpy.data.images.load(p + "_0001.png", check_existing=False); i.colorspace_settings.name = "Non-Color"; i.alpha_mode = "CHANNEL_PACKED"
    a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); return a.reshape(H_, L_, 4) * 255


def ecart(nom):
    a, b = exporte(nom, "BLENDER"), exporte(nom, "RAPIDE"); par = rendu_2d.dernier["par"]
    g = lambda x: (x[..., :3] * x[..., 3:] / 255).reshape(H_ // 4, 4, L_ // 4, 4, 3).mean((1, 3))      # le grain de Blender se lisse
    for q, x in (("Blender", a), ("moteur", b)):         # chaque carte lit un peu autrement une image réduite : ces chiffres disent lequel des deux a bougé
        print("DIAG", nom, q, "en travers", g(x)[75, ::2, 0].round().astype(int).tolist(), "de haut en bas", g(x)[::2, 120, 1].round().astype(int).tolist(), flush=True)
    e = np.abs(g(a) - g(b)); return par, round(float(e.mean()), 2), round(float(e.max()), 1), g(a)[75, ::2, 0][:60], g(b)[75, ::2, 0][:60]


if moteur_2d.bibliotheque() is None:
    print("INFO pas de bibliothèque ici : rien à comparer")
else:
    with moteur_2d.Moteur(moteur_2d.bibliotheque(), 64, 64) as m: SIMULE = any(x in m.carte().lower() for x in ("llvmpipe", "lavapipe", "swiftshader"))
    compo(w=L_, h=H_); sc.frame_start = sc.frame_end = 1; sc.eevee.taa_render_samples = 32
    o, r = pose("plein")
    for v in (6, 12, 20, 40, 60, 90):
        o[r] = float(v); o.update_tag(); par, moyen, pire, a, b = ecart(f"flou_{v}")
        loin = np.abs(b - VRAIE[v]); ok(f"flou de {v} pixels : la même image qu'une vraie carte", par != "Blender" and loin.max() < 8, (par, round(float(loin.mean()), 2), round(float(loin.max()), 1)))
        if SIMULE and np.abs(a - VRAIE[v]).max() > 5:
            print("INFO", v, "pixels : la simulation de cette machine étale plus le flou de Blender qu'une vraie carte ; écart avec elle", (moyen, pire)); continue
        ok(f"flou de {v} pixels : la même image que Blender, bords compris", moyen < 2 and pire < (26 if SIMULE else 16), (moyen, pire))
    O.add_layer("EXEC_DEFAULT", kind="RECT"); q = C.object; q.scale = (.1, .1, 1); q.location.z += .5; q.active_material.ak_mode = "SCREEN"; o[r] = 20.0; o.update_tag(); C.view_layer.update()
    par, moyen, pire = ecart("fusion")[:3]; ok("fond transparent et mode de fusion : les bords s'assombrissent comme dans Blender", par != "Blender" and moyen < 2.5 and pire < 26, (par, moyen, pire))
    o[r] = 150.0; o.update_tag(); exporte("fort", "RAPIDE"); ok("un flou très fort : Blender", rendu_2d.dernier["par"] == "Blender", rendu_2d.dernier)
    bpy.data.objects.remove(o); o, r = pose("troue", trou=True); o[r] = 10.0; o.update_tag(); exporte("troue", "RAPIDE"); ok("une image qui a sa propre transparence : Blender", rendu_2d.dernier["par"] == "Blender", rendu_2d.dernier)
print("FIN")
