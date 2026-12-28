"""Les clés de l'effet Soulignement : le trait se dessine, puis s'efface, à partir de la tête de lecture"""
from . import text_prets
from .fx_pile import path
from .reperes import T


def trace(context, o, i, out=False):
    """Deux clés à partir de la tête de lecture : le trait se dessine, ou s'efface dans le même sens"""
    s, q, key = context.scene, T(), "debut" if out else "fin"
    f, fps = s.frame_current, s.render.fps / (s.render.fps_base or 1)
    p = path(i, key)
    for c in list(q.curves_for(o, p)):
        for x in sorted({k.co.x for k in c.keyframe_points}, reverse=True):
            o.keyframe_delete(p, frame=x)
    letters = sum(not c.isspace() for c in o.data.body)
    d = max(4, round(min(2.4, .45 + .022 * letters) * fps))
    text_prets.pose_keys(o, i, key, [(f, 0), (f + d, 100)], True)
    q.show(o, {path(i, key)} | set(q.shown(o)))
    q.redraw()
    s.frame_set(f)
