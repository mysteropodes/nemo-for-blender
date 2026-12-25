"""Les poses clés : ce que comptent la pelure d'oignon, J et K, F et Feuilleter. Un intermédiaire calculé n'en est pas une.
Blender compte ses fantômes en dessins, intermédiaires compris, et ne garde les poses qu'ensuite : le nombre à lui donner change donc avec l'image."""


def real(ks):
    """Les images des poses, sans les intermédiaires"""
    return [k for k, v in ks.items() if v != "TWEEN"]


def seen(ks):
    """Les poses qui se voient : une case vide ne montre rien, la pelure passe à la suivante"""
    return [k for k, v in ks.items() if v not in {"TWEEN", "EMPTY"}]


def before(ks, f, L=None):
    """Les poses d'avant le dessin affiché à l'image f ; sur un intermédiaire, la première est celle d'où il part"""
    now = max((k for k in ks if k <= f), default=None)
    return [k for k in (real(ks) if L is None else L) if now is not None and k < now]


def shown(ks, f, n_in, n_out, only=True):
    """(dessins fantômes d'avant, d'après) à l'image f. only : les poses seulement"""
    L = seen(ks) if only else list(ks)
    return before(ks, f, L)[-n_in:] if n_in else [], [k for k in L if k > f][:n_out]


def ghosts(ks, f, n_in, n_out, opacity, only=True, loop=False, others=False):
    """Les réglages à donner à Blender pour voir ces fantômes. others : le calque a des images clés d'autres sortes, posées hors du kit"""
    old, new = shown(ks, f, n_in, n_out, only)
    L, every = seen(ks) if only else list(ks), list(ks)
    a, b = sum(old[0] <= k for k in every if k <= f) - 1 if old else 0, sum(f < k <= new[-1] for k in every) if new else 0
    more = [k for k in L if k <= f][:n_out - len(new)] if loop else []
    if more:                                            # en fin de cycle, la suite est la première pose
        b = sum(k > f for k in every) + every.index(more[-1]) + 1
    far = a > len(old) or b > len(new) + len(more)      # l'atténuation de Blender suit les dessins comptés : avec des intermédiaires, les poses s'effaceraient
    return {"onion_mode": "RELATIVE", "onion_keyframe_type": "KEYFRAME" if only and not others else "ALL", "ghost_before_range": a, "ghost_after_range": b,
            "use_onion_loop": bool(more), "use_onion_fade": not far, "onion_factor": min(1.0, 2 * opacity) if far else opacity}


def around(ks, f, n_in, n_out, by="DRAWING", only=True, loop=False):
    """[(image clé, "IN" ou "OUT", rang en partant du plus proche)] des fantômes à l'image f, pour qui les dessine lui-même"""
    if by == "FRAME":
        now = max((k for k in ks if k <= f), default=None)
        old, new = [k for k in ks if f - n_in <= k <= f and k != now], [k for k in ks if f < k <= f + n_out]
    else:
        old, new = shown(ks, f, n_in, n_out, only)
        if loop:                                        # en fin de cycle, la suite est la première pose
            new = new + [k for k in (seen(ks) if only else list(ks)) if k <= f][:n_out - len(new)]
    now = max((k for k in ks if k <= f), default=None)
    return [(k, "IN", i) for i, k in enumerate(reversed(old))] + [(k, "OUT", i) for i, k in enumerate(new) if k != now]


def plain(by, n_in, n_out, opacity):
    """Les mêmes réglages sans compte : pour un projet ouvert dans un Blender sans le kit, et pour compter en images"""
    return {"onion_mode": "RELATIVE" if by == "DRAWING" else "ABSOLUTE", "onion_keyframe_type": "ALL", "ghost_before_range": n_in, "ghost_after_range": n_out,
            "use_onion_loop": False, "use_onion_fade": True, "onion_factor": opacity}


# ---------------------------------------------------------------- une barre par dessin voisin
BARS = 8                                                # de chaque côté ; au-delà, c'est la dernière barre qui compte


def fade(opacity):
    """Le dégradé de Blender : le dessin le plus proche à cette opacité, le deuxième à la moitié, le troisième au tiers…"""
    return [max(.1, opacity / (i + 1)) if opacity > 0 else 0.0 for i in range(BARS)]


def weights(ks, f, n_in, n_out, old, new, by="DRAWING", only=True, loop=False):
    """[(image clé, "IN" ou "OUT", opacité)] des fantômes, chacun à la hauteur de sa barre. En images, la barre compte la distance ; en dessins, le rang"""
    out = []
    for k, side, i in around(ks, f, n_in, n_out, by, only, loop):
        i = abs(f - k) - 1 if by == "FRAME" else i
        a = (old if side == "IN" else new)[max(0, min(i, BARS - 1))]
        if a > 0:
            out.append((k, side, a))
    return out


def raised(bars, n, i, v):
    """Met la barre i à v → (les barres, combien de dessins montrer). Lever une barre plus loin que la dernière montre son dessin, sans allumer ceux d'entre les deux ;
    les dernières, une fois éteintes, sortent du compte et retrouvent une hauteur ordinaire pour la prochaine fois"""
    b, v = list(bars), min(1.0, max(0.0, v))
    if v > 0:
        for j in range(min(n, BARS), i):
            b[j] = 0.0
    b[i] = v
    n = max(n, i + 1) if v > 0 else n
    while n and b[min(n, BARS) - 1] <= 0:
        n = min(n, BARS) - 1
    return b[:n] + [q or r for q, r in zip(b[n:], fade(.5)[n:])], n
