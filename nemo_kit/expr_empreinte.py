"""L'empreinte des clés qu'une expression a lues : si elle change, l'expression se recalcule"""
import numpy as np
from .reperes import T


def courbes(o, p):
    s = []
    for fc in T().curves_for(o, p):
        K = fc.keyframe_points
        a = np.empty(len(K) * 2, np.float32)
        s.append(fc.array_index)
        for n in ("co", "handle_left", "handle_right"):
            K.foreach_get(n, a)
            s.append(a.tobytes())
        for n in ("interpolation", "easing"):
            e = np.empty(len(K), np.int32)
            K.foreach_get(n, e)
            s.append(e.tobytes())
        s += [(m.type, m.mute, *(round(getattr(m, n), 5) for n in ("scale", "strength", "phase", "offset", "cycles_after", "cycles_before") if hasattr(m, n)), getattr(m, "mode_after", ""), getattr(m, "mode_before", "")) for m in fc.modifiers if not m.name.startswith("AK net")]
    return s
