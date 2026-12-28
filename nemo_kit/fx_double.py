"""Cmd+D avec un effet choisi : son double juste après lui, avec ses réglages, ses clés, ses expressions et son nom. Le calque, lui, n'est pas copié"""
from . import fx, fx_clip, fx_ordre, fx_pile
from .reperes import T


def double(context):
    """→ None sans effet choisi, sinon ce qui n'a pas pu se faire"""
    L = [q for q in fx_clip.chosen(context) if q[0] == "FX"]
    if not L:
        return None
    s, new, lost = context.scene, [], []
    fps, link = s.render.fps / s.render.fps_base, fx_clip.held.get("link", False)
    fx_clip.held["link"] = False                        # un double, pas une copie qui suit l'original
    try:
        for _w, nom, i, kind in L:
            o = s.objects[nom]
            n, e = fx_clip.paste_fx(context, o, fx_clip.read_fx(o, i, 0.0, fps), 0.0, fps)
            lost += e
            if n is None:
                continue
            S = [q[0] for q in fx_pile.stack(o)]
            apres = S[S.index(i) + 1]
            if apres != n:
                fx.save(o, fx_ordre.place(fx_pile.stack(o), {n}, apres))
            new.append(("FX", nom, n, kind))
    finally:
        fx_clip.held["link"] = link
    if new:
        fx_clip.picked[:] = new
    s.frame_set(s.frame_current)
    T().redraw()
    return list(dict.fromkeys(lost))
