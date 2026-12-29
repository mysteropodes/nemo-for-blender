"""Les clés de l'effet Écriture : le texte s'écrit à partir de la tête de lecture"""
import numpy as np
from . import ecrire, ecrire_pose as pose, text_prets
from .fx_pile import path
from .reperes import T

SPEED = 5.5                                             # en tailles de texte par seconde


def write_keys(context, o, i):
    """Deux clés à partir de la tête de lecture : le texte s'écrit, à la vitesse d'une main"""
    s, q, p = context.scene, T(), path(i, "fin")
    f, fps = s.frame_current, s.render.fps / (s.render.fps_base or 1)
    for c in list(q.curves_for(o, p)):
        for x in sorted({k.co.x for k in c.keyframe_points}, reverse=True):
            o.keyframe_delete(p, frame=x)
    h, _n, _m = pose.fill(o, i)
    d = np.zeros(len(h.data.vertices), np.float32)
    h.data.attributes[ecrire.LAST].data.foreach_get("value", d)
    v = np.zeros(len(d), np.float32)
    h.data.attributes[ecrire.LONG].data.foreach_get("value", v)
    n = int(d.argmax())
    whole = v[n] / max(d[n], 1e-6)                      # longueur à écrire, en parts de la taille du texte
    text_prets.pose_keys(o, i, "fin", [(f, 0), (f + max(6, round(min(12, .3 + whole / SPEED) * fps)), 100)], False)
    q.show(o, {p} | set(q.shown(o)))
    q.redraw()
    s.frame_set(f)
