"""Les arrivées et les départs tout prêts de l'effet Boîte : ils posent les clés d'Ouverture et de Fermeture à partir de la tête de lecture"""
from . import boite_table as t, fx, fx_pile, text_prets
from .boite_pose import chosen, pieces
from .reperes import T

# clé : (nom, réglages posés en plus). D'abord les façons simples, qui portent le numéro de leur nom dans la table
MIX = {
    "PASSE": ("Un bloc passe et découvre le texte", {"cache": 4, "entree": 0, "sortie": 0}),
    "DEDANS": ("S'ouvre, puis le texte monte dedans", {"cache": 1, "entree": 0, "haut": 2}),
    "REBOND": ("Grandit et dépasse un peu", {"entree": 6, "depasse": 100}),
    "FRAPPE": ("Suit les lettres tapées une à une", {"mesure": 1, "entree": 0}),
    "CHANTE": ("Avance mot à mot, comme un karaoké", {"par": 2, "cache": 3, "entree": 0, "casc": 100, "ordre": 0, "doux": 0}),
    "SAUTE": ("Saute d'un mot au suivant", {"par": 2, "entree": 0, "sortie": 0, "casc": 100, "ordre": 0, "doux": 100}),
}


def names(out):
    """[(clé, nom)] de ce que propose le menu"""
    return [(str(n), s) for n, s in enumerate(t.FACONS)] + ([] if out else [(k, q[0]) for k, q in MIX.items()])


def put(o, i, **values):
    for k, v in values.items():
        o[fx_pile.prop(i, k)] = float(v)


def get(o, i, k):
    return o.get(fx_pile.prop(i, k), t.START[k])


def clear(o, i, *keys):
    """Les anciennes clés de ces réglages s'en vont : une arrivée remplace la précédente"""
    for k in keys:
        p = fx_pile.path(i, k)
        for c in list(T().curves_for(o, p)):
            for f in sorted({q.co.x for q in c.keyframe_points}, reverse=True):
                o.keyframe_delete(p, frame=f)


def lots(o, i):
    """Combien de boîtes s'animent l'une après l'autre"""
    par = int(get(o, i, "par"))
    L = chosen(o.data.body, par, str(get(o, i, "lesquels")))
    return 1 if not par else max(1, len(pieces(o.data.body, par)) if L is None else len(L))


def timing(o, i, fps):
    """(durée en images, part d'une seule boîte) d'une arrivée ; plusieurs boîtes : elles se suivent, chacune avec sa douceur"""
    n = lots(o, i)
    if n == 1:
        return max(2, round(.6 * fps)), True
    if not get(o, i, "casc"):
        put(o, i, casc=40)
    put(o, i, doux=100)
    return max(3, round(min(2.0, .6 + .08 * n) * fps)), False


def arrive(context, o, i, which):
    """Fait arriver la boîte i à partir de l'image où l'on est"""
    s = context.scene
    f, fps = s.frame_current, s.render.fps / (s.render.fps_base or 1)
    clear(o, i, "ouvre", *(("ferme",) if which in {"PASSE", "SAUTE"} else ()))
    put(o, i, **(MIX[which][1] if which in MIX else {"entree": int(which)}))
    if which in {"CHANTE", "SAUTE"}:
        n = lots(o, i)
        step = max(2, round((.34 if which == "CHANTE" else .5) * fps))
        text_prets.pose_keys(o, i, "ouvre", [(f, 0), (f + step * n, 100)], False)
        if which == "SAUTE":                            # chaque boîte se ferme pendant que la suivante s'ouvre ; la dernière reste
            put(o, i, ferme=0)
            if n > 1:
                text_prets.pose_keys(o, i, "ferme", [(f + step, 0), (f + step * n, 100 * (n - 1) / n)], False)
    elif which == "FRAPPE":
        put(o, i, ouvre=100)
        text_prets.animate(context, o, "TYPE")
    else:
        d, soft = timing(o, i, fps)
        text_prets.pose_keys(o, i, "ouvre", [(f, 0), (f + d, 100)], soft)
        if which == "PASSE":
            text_prets.pose_keys(o, i, "ferme", [(f + d + 2, 0), (f + d * 2 + 2, 100)], soft)
        elif which == "DEDANS":
            s.frame_set(f + round(d * .45))
            text_prets.animate(context, o, "UP", by=1)
    _show(context, o, i, f)


def leave(context, o, i, which):
    """Fait partir la boîte i à partir de l'image où l'on est"""
    s = context.scene
    f, fps = s.frame_current, s.render.fps / (s.render.fps_base or 1)
    clear(o, i, "ferme")
    put(o, i, sortie=int(which))
    d, soft = timing(o, i, fps)
    text_prets.pose_keys(o, i, "ferme", [(f, 0), (f + round(d * .8), 100)], soft)
    _show(context, o, i, f)


def _show(context, o, i, f):
    """La timeline montre les réglages qui viennent de recevoir des clés"""
    fx.rebuild(o)
    q = T()
    q.show(o, {fx_pile.path(i, k) for k in ("ouvre", "ferme") if q.curves_for(o, fx_pile.path(i, k))} | set(q.shown(o)))
    q.redraw()
    context.scene.frame_set(f)
