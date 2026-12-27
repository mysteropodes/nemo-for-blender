"""Une suite d'images relue sur le disque garde l'image du moment, au lieu du rose de « 0000.png » : calque Rive recalculé, média rechargé"""
import glob, json, os, re, sys; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import footage, pixels, rive_atelier, rive_calque
from bl_ext.user_default.nemo_kit.fx_noeuds import image_node
D = os.path.join(OUT, "suite"); os.makedirs(D, exist_ok=True)


def ecrit(vert):
    for i in range(1, 21):
        a = np.zeros((90, 160, 3), np.uint8); a[..., 0], a[..., 1] = i * 10, vert
        pixels.png(os.path.join(D, f"{i:04d}.png"), a)


def lue(o):
    """L'image de la suite que Blender montre en ce moment"""
    m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).material_slots[0].material
    return next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image).image_user.frame_current


compo(160, 90); ecrit(0); sc.frame_set(1)
o = footage.add_image(bpy.context, os.path.join(D, "0001.png"), True); img = image_node(o).image
avant = rendu("avant", 7)(80, 45); f = lue(o); ok("la suite joue", img.source == "SEQUENCE" and f == 7 and avant[1] < 5, (img.source, f, avant))
ecrit(200); o[rive_calque.CLE] = json.dumps({"id": "e55a1e55a1", "src": os.path.join(D, "absent.riv")}); rive_calque._suivi["e55a1e55a1"] = [""] * 20
vraie, rive_atelier.releve = rive_atelier.releve, lambda: [("e55a1e55a1", 6, "x")]
try: fait = rive_calque.releve()
finally: rive_atelier.releve = vraie
ok("calque Rive recalcule : toujours la meme image", fait and lue(o) == 7, lue(o))
apres = rendu("apres", 7)(80, 45); ok("et son nouveau dessin", abs(apres[0] - avant[0]) < 4 and apres[1] > 150, (avant, apres))
del o[rive_calque.CLE]; sc.frame_set(9); pixels.relit(img); ok("media recharge", lue(o) == 9, lue(o))
MO = pixels.poids(1), pixels.poids(84210), pixels.poids(999499), pixels.poids(999500), pixels.poids(1123456); ok("poids lisibles", [q.split()[0] for q in MO] == ["0.001", "84.2", "999", "1.0", "1.1"], MO)
import bl_ext.user_default.nemo_kit as K
seuls = [os.path.basename(p) for p in glob.glob(os.path.join(os.path.dirname(K.__file__), "*.py")) if re.search(r"\b(i|img|image)\.reload\(\)", open(p, encoding="utf-8").read())]
ok("tout le kit relit par la", seuls == ["pixels.py"], seuls)
