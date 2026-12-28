"""Déplacer des images clés sans les perdre : les poser, les trier à la fin du geste, régler leur influence, ajouter ou retirer du temps"""
from . import dossier, dossiers_lus, drawings, marques_calque, physique_notes, remap, temps_lecture, tlinks
from .reperes import T


# ---------------------------------------------------------------- lecture
def chosen(fcs):
    return [(fc, k) for fc in fcs for k in fc.keyframe_points if k.select_control_point]


def influence(fc, k, side):
    """Influence d'une clé en %, comme la vitesse d'image clé d'After"""
    prev, nxt = T().around(fc, k)
    o = prev if side == "IN" else nxt
    if o is None:
        return None
    if (prev if side == "IN" else k).interpolation != "BEZIER":
        return 0
    h = k.handle_left if side == "IN" else k.handle_right
    return max(0, min(100, abs(h.x - k.co.x) / max(abs(o.co.x - k.co.x), 1e-6) * 100))


def set_influence(pairs, side, v, update=True):
    """Change la longueur de la poignée ; sa pente, donc la vitesse, reste celle de la clé"""
    t, v = T(), max(.1, min(100, v))
    for fc, k in pairs:
        prev, nxt = t.around(fc, k)
        o = prev if side == "IN" else nxt
        if o is None:
            continue
        left = side == "IN"
        seg = prev if left else k
        if seg.interpolation == "CONSTANT":
            continue
        h, x, y = (k.handle_left if left else k.handle_right).copy(), k.co.x, k.co.y
        slope = (h.y - y) / (h.x - x) if seg.interpolation == "BEZIER" and abs(h.x - x) > 1e-4 else 0
        if seg.interpolation != "BEZIER":              # la clé d'en face reste droite : seul ce côté s'adoucit
            far = k if o is prev else o
            seg.interpolation = "BEZIER"
            a, b = (prev, k) if left else (k, nxt)
            a.handle_right_type = b.handle_left_type = "FREE"
            third = (b.co - a.co) / 3
            a.handle_right, b.handle_left = a.co + third, b.co - third
        k.handle_left_type = k.handle_right_type = "FREE"
        nx = x + (o.co.x - x) * v / 100
        if left:
            k.handle_left = (nx, y + slope * (nx - x))
        else:
            k.handle_right = (nx, y + slope * (nx - x))
    if update:                                         # invalide les clés gardées en mémoire : jamais pendant un glissé
        for fc in {fc.as_pointer(): fc for fc, _k in pairs}.values():
            fc.update()


# ---------------------------------------------------------------- écriture
def store(keys):
    return [(k.co.x, k.handle_left.x, k.handle_right.x) for _f, k in keys]


def put(k, orig, x, fac=1.0):
    k.co.x = x
    k.handle_left.x, k.handle_right.x = x + (orig[1] - orig[0]) * fac, x + (orig[2] - orig[0]) * fac


def renverse(ks, somme):
    """Joue ces clés d'une même courbe à l'envers : l'image x devient somme - x, et chaque côté prend le lissage de l'autre. ks : dans l'ordre du temps"""
    how = [(k.interpolation, k.easing) for k in ks]
    for i, k in enumerate(ks):
        old, hl, hr = k.co.x, k.handle_left.copy(), k.handle_right.copy()
        n = somme - old
        k.handle_left_type = k.handle_right_type = "FREE"
        k.co.x = n
        k.handle_left, k.handle_right = (n - (hr.x - old), hr.y), (n + (old - hl.x), hl.y)
        if len(set(how)) > 1 or how[0][0] not in {"BEZIER", "LINEAR", "CONSTANT"}:      # le palier d'un tronçon est écrit sur sa clé de gauche : à l'envers, c'est l'autre
            k.interpolation = how[i - 1][0]
            k.easing = {"EASE_IN": "EASE_OUT", "EASE_OUT": "EASE_IN"}.get(how[i - 1][1], how[i - 1][1])
        if k.amplitude > 512:                           # tangentes du chemin (voir traj.py)
            k.amplitude, k.period = k.period, k.amplitude


def finish(keys):
    """Trie, puis retire les clés écrasées par une clé déplacée au même endroit"""
    for fc in {fc.as_pointer(): fc for fc, _k in keys}.values():
        fc.update()
        moved = {round(k.co.x, 2) for k in fc.keyframe_points if k.select_control_point}
        for x in moved:
            same = [i for i, k in enumerate(fc.keyframe_points) if abs(k.co.x - x) < .1]
            keep = next((i for i in same if fc.keyframe_points[i].select_control_point), None)
            for i in reversed(same):
                if i != keep:
                    fc.keyframe_points.remove(fc.keyframe_points[i], fast=True)
        fc.update()


def time_offset(context, c, n):
    """Ajoute n images à l'image c, ou en retire si n < 0 : clés, points d'entrée et de sortie et marqueurs suivent.
    Même règle que l'extension TimeOffset ; les calques verrouillés ou masqués ne bougent pas."""
    t, sc = T(), context.scene

    def move(x):
        return (x + n if x >= c else x) if n > 0 else (x + n if x >= c else c + n if x > c + n else x)
    hid = dossiers_lus.marked(sc, "ak_hide")
    layers = [o for o in t.layers(context) if not o.hide_select and o.ak_visible and o not in hid and "ak_cp_de" not in o]     # le contenu d'une compo posée a son propre temps : c'est elle qui se décale
    gone, whole = 0, set()
    for o in layers:                                    # à vitesse normale, elle y reste : son temps glisse avec son début, au lieu de s'étirer
        if "ak_cp" in o and temps_lecture.steady(o, sc):
            a = t.span_of(o, sc)[0]
            for fc in t.curves_of(o):
                if fc.data_path == temps_lecture.PATH:
                    whole.add(fc.as_pointer())
                    for k in fc.keyframe_points:
                        put(k, (k.co.x, k.handle_left.x, k.handle_right.x), k.co.x + move(a) - a)
                    fc.update()
    for fc in [q for q in t.all_curves(layers) if q.as_pointer() not in whole]:
        if n < 0:
            cut = [i for i, k in enumerate(fc.keyframe_points) if c + n - .01 <= k.co.x < c - .01]
            if cut and drawings.mine(fc) and not any(abs(k.co.x - c) < .01 for k in fc.keyframe_points):
                cut.pop()                              # ce dessin se voit encore après la coupe : il vient au bord
            for i in reversed(cut):
                if len(fc.keyframe_points) > 1:        # la dernière clé garde sa valeur : elle vient au bord
                    fc.keyframe_points.remove(fc.keyframe_points[i], fast=True)
                    gone += 1
        for k in fc.keyframe_points:
            put(k, (k.co.x, k.handle_left.x, k.handle_right.x), move(k.co.x))
        fc.update()
    for o in layers:
        a, b = t.span_of(o, sc)
        if o.ak_duree or a >= c and n > 0 and not dossier.is_ctl(o):
            i2, o2 = move(a), move(b)
            if n < 0 and b >= sc.frame_end:            # un calque qui va jusqu'au bout de la compo y reste
                o2 = b
            t.give_span(o, sc)
            t.set_span(o, i2, max(i2, o2))
        marques_calque.remap(o, move)
        physique_notes.revise(o, (move, 1.0))
        film = remap.film(o)
        if film and "ak_start" in film and film["ak_start"] >= c:
            remap.place(film, move(film["ak_start"]))
    for m in sc.timeline_markers:
        m.frame = round(move(m.frame))
    if n < 0:
        sc.frame_set(max(sc.frame_start, c + n))
    tlinks.sync(sc)
    t.refresh_visibility(sc)
    return gone, len(t.layers(context)) - len(layers)
