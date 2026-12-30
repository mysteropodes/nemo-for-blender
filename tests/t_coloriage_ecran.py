"""À la souris : un dessin colorié au pot, « Colorier la suite », les repères à vérifier dans la vue, la flèche qui y mène, annuler, arrêter avec Échap."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from flottante import *
from personnage import *
from bl_ext.user_default.nemo_kit import anim2d, bucket, coloriage as K, coloriage_ui as cu, couleur, fill2d
o = lambda: couleur.line_of(bpy.context.object) or bpy.context.object
c = lambda: couleur.mate(o())
CORPS = {1: corps(taille=.95), 5: corps(bras=.5, tete=.4, taille=.95, x=.4), 9: corps(bras=1, jambes=.3, tete=.9, taille=.95, x=.8, langue=True), 13: corps(bras=.3, angle=-.35, taille=.95, x=.4)}
nz = lambda: [len(couleur.zones(bucket.shown(c().data.layers[0], f))) for f in CORPS] if c() else []
def pret():
    q = o(); [q.data.layers[0].frames.remove(f) for f in [k.frame_number for k in q.data.layers[0].frames]]
    for f, C in CORPS.items(): pose_traits(q, f, traits(C, .012, f), .025)
    S().frame_end = 24; S().frame_set(1); S().ak_pot.apart = True; anim2d.touch(q)
def peint():
    """Le pot, sur le premier dessin seulement"""
    s = S().ak_pot; s.frames = "ONE"; q = o(); E = np.concatenate([w for w, _f, _r in bucket.walls(bpy.context, q, 1, "LAYER")])
    with vue():
        for _n, P, col in CORPS[1]:
            X = [p for p in np.stack(np.meshgrid(np.linspace(P[:, 0].min(), P[:, 0].max(), 14)[1:-1], np.linspace(P[:, 1].min(), P[:, 1].max(), 14)[1:-1]), -1).reshape(-1, 2) if vraie(CORPS[1], p) == col and dedans(p[None], P)[0]]
            if X: S().tool_settings.gpencil_paint.brush.color = col; S().tool_settings.gpencil_paint.brush.strength = 1; bucket.pour(bpy.context, q, tuple(X[int(np.argmax([np.linalg.norm(E - x, axis=1).min() for x in X]))]))
    s.frames = "ALL"
def op(nom, **k):
    def f():
        with vue(): M["r"] = getattr(bpy.ops.nemo_kit, nom)("INVOKE_DEFAULT", **k)
    return f
fini = quand(lambda: not cu._etat, 6, 200)
ici = lambda p: ecr(*__import__("bl_ext.user_default.nemo_kit.traits_pose", fromlist=["x"]).plane(o(), S())[0]([p])[0])
def orange(nom, p):
    """Le tour d'un repère, dans la capture"""
    x, y = ici(p); P = [pixel(nom, x + a, y + b) for a in range(-14, 15, 2) for b in (-1, 0, 1)]; return any(q[0] > .7 and .35 < q[1] < .8 and q[2] < .45 for q in P)
langue = CORPS[9][-1][1].mean(0)
Q = [debut, *PAUSE, calque, *PAUSE, pret, outil("BUCKET"), *PAUSE, op("coloriage"), *PAUSE, dit("sans couleur : refusé", lambda: M["r"] == {"CANCELLED"} and c() is None), peint, *PAUSE, dit("le premier dessin seul est colorié", lambda: nz()[0] > 14 and not any(nz()[1:]), nz), shot("modele"),
     op("coloriage"), dit("le calcul se fait pendant que la fenêtre vit", lambda: M["r"] == {"RUNNING_MODAL"}, lambda: M["r"]), lambda: ev(*ecr(960, 540), "ESC", "PRESS"), fini, *PAUSE, dit("Échap : rien n'est posé", lambda: not any(nz()[1:]), nz),
     lambda: bpy.ops.ed.undo_push(message="depart"), op("coloriage"), fini, *PAUSE, *PAUSE, dit("toute la suite est coloriée", lambda: min(nz()) > 14, nz), shot("suite"), dit("des zones à vérifier", lambda: 9 in K.tous_doutes(c()), lambda: K.tous_doutes(c())),
     *[op("coloriage_voir", do="NEXT")] * 1, *PAUSE, note("vu", lambda: S().frame_current), dit("la flèche mène au premier doute", lambda: M["vu"] == min(K.tous_doutes(c()))), lambda: S().frame_set(9), *PAUSE, *PAUSE, shot("doute"),
     dit("un repère orange sur la langue", lambda: orange("doute", langue)), lambda: setattr(S().ak_pot, "frames", "ONE"), lambda: setattr(S().tool_settings.gpencil_paint.brush, "color", VERT), geste(lambda: [lambda: clic(*ici(langue))]), *PAUSE, *PAUSE, shot("regle"),
     dit("un clic du pot règle ce doute", lambda: not any(np.linalg.norm(np.subtract(q[:2], langue)) < .2 for q in K.doutes(c(), 9)), lambda: K.doutes(c(), 9)), annule, *PAUSE, *PAUSE, annule, *PAUSE, *PAUSE, dit("Cmd+Z retire tout le coloriage", lambda: not any(nz()[1:]), nz)]
deroule(Q)
