"""Provisoire : trois défauts signalés par une contribution touchent-ils encore cette version ? Observe et raconte, sans juger."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import footage, largeurs, panes, track, track_points, units
SEQ = os.environ["S"] + "/vid/seq/a_0001.png"
def colonnes(q):
    def f():
        for a in W().screen.areas:
            sp = a.spaces.active
            if a.type == "NLA_EDITOR" and sp.dopesheet.filter_text[:1] == "§":
                print("DIAG bande", q, sp.dopesheet.filter_text, "zone", a.width, "volet", next(r.width for r in a.regions if r.type == "UI"), "liste ouverte", sp.show_region_channels, [(r.type, r.x - a.x, r.width) for r in a.regions if r.width > 1], flush=True)
    return f
def rouvre():
    for a in W().screen.areas:
        if a.type == "NLA_EDITOR":
            with largeurs.chez(a): a.spaces.active.show_region_channels = True
def pose():
    with vue(): o = footage.add_image(bpy.context, SEQ, True); o.name = "Vidéo"; S().frame_set(o.ak_entree); units.T().pick(bpy.context, [o])
    print("DIAG volet Suivi : temps déjà noté à l'import", "ak_start" in o, flush=True)
def nue():
    o = O("Vidéo"); [o.__delitem__(k) for k in ("ak_start", "ak_first", "ak_n", "ak_fps", "ak_stretch") if k in o]; print("DIAG volet Suivi : temps effacé, points", len(track.points(o)), flush=True)
    for a in W().screen.areas: a.tag_redraw()
def matte():
    """Le cas dit par l'auteur : une vidéo qui vient de devenir un cache"""
    o = O("Vidéo"); print("DIAG volet Suivi après dessin : temps noté", "ak_start" in o, flush=True)
def echap():
    """Une vraie touche Échap, par le serveur d'écran : une touche simulée dans Blender ne lève pas son drapeau d'arrêt"""
    import ctypes, ctypes.util
    n = ctypes.util.find_library("Xtst")
    if not n: print("DIAG Échap : pas de bibliothèque Xtst", flush=True); return
    X, T_ = ctypes.CDLL(ctypes.util.find_library("X11")), ctypes.CDLL(n); X.XOpenDisplay.restype = ctypes.c_void_p; d = ctypes.c_void_p(X.XOpenDisplay(None)); r = X.XDefaultRootWindow; r.restype = ctypes.c_ulong
    T_.XTestFakeMotionEvent(d, -1, 900, 500, 0); X.XFlush(d)
    k = X.XKeysymToKeycode(d, ctypes.c_ulong(0xff1b)); T_.XTestFakeKeyEvent(d, k, 1, 0); T_.XTestFakeKeyEvent(d, k, 0, 0); X.XFlush(d); print("DIAG Échap : vraie touche envoyée, code", k, flush=True)
def do(k):
    def f():
        with vue(): bpy.ops.nemo_kit.track_do(do=k)
    return f
def suit(q):
    def f():
        o = O("Vidéo"); c = o.ak_clip; t = track.points(o)[0]
        for m in [m.frame for m in t.markers if m.frame != 1]: t.markers.delete_frame(m)
        t.select = True; f1 = track_points.run(bpy.context, c, 1, 10); print("DIAG suivi", q, ": demandé 10 images, rendu", f1, ", images vraiment suivies", len(track.marks(t)), flush=True)
    return f
Q = [esc, rien, colonnes("départ"), rouvre, *[rien] * 12, colonnes("liste rouverte"), lambda: panes.show(bpy.context, "Suivi", "R"), rien, pose, *[rien] * 4, nue, *[rien] * 6, matte, do("ADD"), rien, rien, suit("avant Échap"), rien, echap, *[rien] * 8, suit("après Échap"), rien, shot("fin")]
deroule(Q)
