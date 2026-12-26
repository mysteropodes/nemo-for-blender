"""Vectoriser une image : les formes redonnent l'image, sans filet entre les calques, à sa place, et le fichier rouvert est pareil"""
import sys, os, time, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import dossier, units, vecto
from bl_ext.user_default.nemo_kit.footage import add_image
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
W_, H_ = 480, 270


def lire(chemin):
    i = bpy.data.images.load(chemin, check_existing=False); i.colorspace_settings.name = "Non-Color"
    p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); w, h = i.size; bpy.data.images.remove(i)
    return p.reshape(h, w, 4)[::-1] * 255


def tout(nom):
    rendu(nom, 1); return lire(f"{OUT}/{nom}.png")


def dessin(nom, k=4, vide=False):
    """Un fond bleu, un anneau rouge, un carré jaune qui le touche, un filet noir : bords adoucis"""
    y, x = (np.mgrid[0:H_ * k, 0:W_ * k] + .5) / k
    a = np.ones((H_ * k, W_ * k, 4), np.float32); a[..., :3] = (.1, .3, .7)
    if vide: a[..., 3] = 0
    r = np.hypot(x - 160, y - 135)
    for m, c in (((r < 90) & (r > 45), (.85, .15, .1)), ((abs(x - 300) < 55) & (abs(y - 135) < 55), (.95, .8, .1)), ((abs(y - 240) < 2) & (abs(x - 240) < 200), (0, 0, 0))):
        a[m] = (*c, 1)
    a = a.reshape(H_, k, W_, k, 4).mean((1, 3)); i = bpy.data.images.new(nom, W_, H_, alpha=True); i.pixels.foreach_set(a[::-1].ravel()); i.filepath_raw = f"{OUT}/{nom}.png"; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)
    return f"{OUT}/{nom}.png"


def formes(): return [o for o in C.scene.objects if o.type == "CURVE" and o.get("ak_calque")]


def neuf():
    compo(W_, H_)


try:
    p = dessin("source"); vide = dessin("source_vide", vide=True)
    neuf(); ref = lire(p); avant = {k: len(getattr(bpy.data, k)) for k in ("images", "grease_pencils", "scenes")}
    t = time.time(); r = A.vectorize("EXEC_DEFAULT", True, filepath=p); t = time.time() - t
    L = formes(); ok("quatre couleurs, quatre calques", r == {"FINISHED"} and len(L) == 4, (len(L), [o.name for o in L]))
    ok("rien ne reste du travail", avant == {k: len(getattr(bpy.data, k)) for k in avant}, avant)
    im = tout("couleurs"); e = np.abs(im - ref)[..., :3].max(-1); ok("la même image", e.mean() < 2 and (e > 40).mean() < .02, (round(float(e.mean()), 2), round(float((e > 40).mean()), 5), f"{t:.2f} s"))
    n = sum(len(s.bezier_points) for o in L for s in o.data.splines); ok("peu de points : facile à retoucher", n < 70, n)
    neuf(); A.vectorize("EXEC_DEFAULT", True, filepath=p, bare=True); ok("sans la couleur du fond", len(formes()) == 3)
    neuf(); A.vectorize("EXEC_DEFAULT", True, filepath=vide); ok("le vide reste vide", len(formes()) == 3, [o.name for o in formes()])
    neuf(); A.vectorize("EXEC_DEFAULT", True, filepath=p, how="INK", limit=20); L = formes(); ok("au trait : une seule forme", len(L) == 1, [o.name for o in L])
    neuf(); add_image(C, p); o = C.object; o.location.x, o.location.y, o.rotation_euler.z, o.scale = .6, -.3, .3, (.5, .5, 1); C.view_layer.update(); a = tout("calque")
    r = A.vectorize("EXEC_DEFAULT", True, how="COLOR", bare=False); b = tout("calque_vecto"); e = np.abs(a - b)[..., :3].max(-1); ok("à la place du calque, tourné et réduit", r == {"FINISHED"} and not o.ak_visible and e.mean() < 1.5, round(float(e.mean()), 2))
    bpy.ops.wm.save_as_mainfile(filepath=OUT + "/vecto.blend"); bpy.ops.wm.open_mainfile(filepath=OUT + "/vecto.blend"); C = bpy.context; import commun; commun.sc = C.scene; c = tout("rouvert"); ok("rouvert, pareil", np.abs(b - c).max() < 3, float(np.abs(b - c).max()))
    # deux disques et un trou : un calque par morceau, le trou reste avec le sien
    y, x = np.mgrid[0:200, 0:300]; a = np.ones((200, 300, 4), np.float32)
    for q in (70, 220): a[np.hypot(x - q, y - 100) < 50, :3] = (.8, .1, .1)
    a[np.hypot(x - 70, y - 100) < 20, :3] = 1; i = bpy.data.images.new("deux", 300, 200); i.pixels.foreach_set(a.ravel()); D = vecto.document(i, "deux", split=True, bare=True)
    ok("un calque par forme, avec son trou", sorted(len(s.subs) for s in D.root.kids) == [1, 2], [(s.name, len(s.subs)) for s in D.root.kids])
    g = np.random.default_rng(3).random((900, 1400, 4), np.float32); g[..., 3] = 1; i = bpy.data.images.new("bruit", 1400, 900); i.pixels.foreach_set(g.ravel()); t = time.time(); vecto.document(i, "bruit"); t = time.time() - t; ok("une image difficile ne bloque pas", t < 40, round(t, 1))
    i = bpy.data.images.new("rien", 64, 64, alpha=True); i.pixels.foreach_set(np.zeros(64 * 64 * 4, np.float32))
    try: vecto.document(i, "rien"); ok("image vide : dite", False)
    except ValueError as x: ok("image vide : dite", str(x) == "Cette image est entièrement transparente", str(x))
    bpy.ops.object.select_all(action="DESELECT"); C.view_layer.objects.active = None; ok("sans image : dit quoi choisir", A.vectorize("EXEC_DEFAULT", True) == {"CANCELLED"})
except Exception:
    traceback.print_exc(); ok("ESSAI", False)
print("FIN")
