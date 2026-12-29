"""Les animations de texte composées : rebonds, grandes arrivées, passages et mouvements sans fin. Rien que des nombres, text_prets les pose.
Une recette réunit plusieurs animateurs qui parcourent le texte l'un derrière l'autre : le premier amène la lettre, les suivants la font rebondir.
Mouvements refaits d'après des idées courantes dans des projets libres (voir THIRD_PARTY.md) ; aucun code n'en vient."""

SQUARE, UP, DOWN, TRIANGLE = 0, 1, 2, 3
LAND, FALL, THROUGH = (-100, 100), (100, -100), (0, 0)      # lissages haut et bas : se pose en douceur, tombe de plus en plus vite, traverse
ARC = (100, -100)                                       # une bosse en cloche, comme une balle
LAST = (100, 0)


def sweep(first, *bumps, rand=0):
    """L'arrivée (propriétés, part du texte en %, lissages), puis des bosses (propriétés, largeur en %, lissages) qui la suivent à la même vitesse"""
    props, part, smooth = first
    whole, done, out = 100 + part + sum(b[1] for b in bumps), part, []
    out.append({"props": props, "shape": UP, "smooth": smooth, "end": part, "rand": rand, "keys": {"t_decalage": [(0, -part), ((100 + part) / whole, 100)]}})
    for more, wide, smooth in bumps:
        out.append({"props": more, "shape": TRIANGLE, "smooth": smooth, "end": wide, "rand": rand, "keys": {"t_decalage": [(done / whole, -wide), ((done + 100 + wide) / whole, 100)]}})
        done += wide
    return out


def wild(props, seed, part=60):
    """Une arrivée où chaque lettre part d'un endroit tiré au sort"""
    return {**sweep((props, part, LAND))[0], "sel": 1, "seed": seed, "speed": 0, "link": 0}


def edge(props, key, a, b, start=0, end=100):
    """Un bord franc de la plage, start ou end, qui avance de a à b"""
    return {"props": props, "shape": SQUARE, "smooth": THROUGH, "keys": {key: [(0, a), (1, b)]}, "start": start, "end": end}


def last_first(props, part, smooth, until=1):
    """Une arrivée qui commence par la dernière lettre ; until : la part du temps où elle est finie"""
    return {"props": props, "shape": DOWN, "smooth": smooth, "end": part, "keys": {"t_decalage": [(0, 100), (until, -part)]}}


def shaken(props, speed, link, seed=1, keys=None, step=False):
    return {"props": props, "shape": SQUARE, "smooth": THROUGH, "sel": 1, "speed": speed, "link": link, "seed": seed, "keys": keys or {}, "step": step}


HIDE = {"t_opacite": 0}
SMALL = {"t_opacite": 0, "t_ech": 40, "t_y": 40}
# clé → (nom, rayon, durée : un nombre de secondes, ou « x » fois celle que demande la longueur du texte, animateurs)
IN, SPRINGS, PASS, LOOP = "Grandes arrivées", "Rebonds", "Passages", "Sans fin"
# les deux bords se recouvrent au milieu : la lettre du centre est cachée tout entière
RECIPES = {
    "ZOOM": ("Arrive de près", IN, "x1.1", sweep(({"t_ech": 400, "t_opacite": 0}, 45, LAND))),
    "WHIRL": ("Tournoie", IN, "x1.1", sweep(({"t_x": 60, "t_y": 110, "t_rot": 180, "t_opacite": 0}, 45, LAND))),
    "ROLL": ("Roule", IN, "x1.2", sweep(({"t_x": -260, "t_rot": -360, "t_opacite": 0}, 60, LAND))),
    "GATHER": ("Se rassemble", IN, "x1.4", [wild({"t_x": 500, "t_rot": 140}, 3), wild({"t_y": 320}, 8), *sweep((HIDE, 60, LAND))]),
    "UNFOLD": ("Se déplie", IN, "x1", sweep(({"t_approche": -45, "t_opacite": 0}, 100, LAND))),
    "CENTER": ("Du centre aux bords", IN, "x.8", [edge(SMALL, "t_fin", 62, 0), edge(SMALL, "t_debut", 38, 100)]),
    "EDGES": ("Des bords au centre", IN, "x.8", [edge(SMALL, "t_debut", 0, 62, end=62), edge(SMALL, "t_fin", 100, 38, start=38)]),
    "BLUR": ("Sort du flou", IN, "x1.1", [*sweep((HIDE, 80, LAND)), {"effect": "blur", "keys": {"rayon": [(0, 45), (.85, 0)]}, "soft": True}]),
    "CINEMA": ("Titre de film", IN, 4, [{"props": HIDE, "shape": SQUARE, "smooth": THROUGH, "keys": {"t_quantite": [(0, 100), (.4, 0)]}, "soft": True},
                                        {"props": {"t_approche": -12}, "shape": SQUARE, "smooth": THROUGH, "keys": {"t_quantite": [(0, 100), (1, 0)]}}]),
    "FLIP": ("Se relève", IN, "x1.2", sweep(({"t_rx": 90, "t_opacite": 0}, 40, LAND), ({"t_rx": -24}, 26, LAST))),
    "DOOR": ("S'ouvre comme une porte", IN, "x1.2", sweep(({"t_ry": 90, "t_z": 300, "t_opacite": 0}, 50, LAND))),
    "DEEP": ("Vient du fond", IN, "x1.2", sweep(({"t_z": 3000, "t_rx": -60, "t_opacite": 0}, 50, LAND))),
    "SOFTIN": ("Se met au net", IN, "x1.3", sweep(({"t_flou": 32, "t_x": 24, "t_opacite": 0}, 55, LAND))),
    "DECODE": ("Se déchiffre", IN, "x1.8", [*sweep((HIDE, 6, THROUGH)), {**sweep(({"t_hasard": 100}, 70, THROUGH))[0], "rand": 1}]),
    "STRETCH": ("S'étire", IN, "x1.4", [last_first({"t_tire": 600}, 70, LAND), last_first(HIDE, 15, THROUGH, .62)]),
    "CARET": ("Machine à écrire avec curseur", IN, "x2", [edge(HIDE, "t_debut", 0, 100), {"effect": "frappe", "keys": {"rythme": [(0, 0), (1, 1)]}, "step": True}]),
    "BOUNCE": ("Rebondit", SPRINGS, "x1.7", sweep(({"t_y": -260, "t_opacite": 0}, 40, FALL), ({"t_y": -70}, 36, ARC), ({"t_y": -22}, 22, ARC))),
    "SPRING": ("Ressort", SPRINGS, "x1.5", sweep(({"t_y": 130, "t_opacite": 0}, 30, THROUGH), ({"t_y": -38}, 30, LAST), ({"t_y": 13}, 30, LAST))),
    "ELASTIC": ("Élastique", SPRINGS, "x1.5", sweep(({"t_ech": 0}, 28, THROUGH), ({"t_ech": 134}, 30, LAST), ({"t_ech": 88}, 28, LAST), ({"t_ech": 104}, 26, LAST))),
    "SWING": ("Se balance", SPRINGS, "x1.7", sweep(({"t_rot": -100, "t_opacite": 0}, 30, THROUGH), ({"t_rot": 32}, 34, LAST), ({"t_rot": -14}, 34, LAST), ({"t_rot": 5}, 34, LAST))),
    "STAMP": ("Coup de tampon", SPRINGS, "x1.2", sweep(({"t_ech": 320, "t_opacite": 0}, 30, FALL), ({"t_ech": 86}, 18, LAST))),
    "PULSE": ("Grossit au passage", PASS, "x1.2", sweep(({}, 0, THROUGH), ({"t_ech": 145}, 50, LAST))[1:]),
    "SPIN": ("Pirouette", PASS, "x1.3", sweep(({"t_rot": -360}, 45, (100, 100)))),
    "COIN": ("Pièce qui tourne", PASS, "x1.3", sweep(({"t_ry": 360}, 45, (100, 100)))),
    "KARAOKE": ("Karaoké", PASS, "x2", [edge({"t_couleur": (1, .35, .05, 1)}, "t_fin", 0, 100)]),
    "NEON": ("Néon qui s'allume", PASS, "x1.5", [*sweep((HIDE, 5, THROUGH), rand=1), shaken(HIDE, 16, 0, 5, {"t_quantite": [(0, 100), (.6, 100), (1, 0)]})]),
    "GLITCH": ("Parasites", PASS, 1.6, [shaken({"t_x": 70, "t_y": 16}, 14, 20, 4, {"t_quantite": [(0, 100), (.13, 0), (.34, 60), (.42, 0), (.72, 100), (.88, 0)]}, True)]),
    "LOOPWAVE": ("Vague sans fin", LOOP, 2, [{**sweep(({}, 0, THROUGH), ({"t_y": -45}, 60, LAST))[1], "loop": True, "keys": {"t_decalage": [(0, -60), (1, 100)]}}]),
    "FLOAT": ("Flotte", LOOP, 0, [shaken({"t_y": 60, "t_rot": 9}, .9, 40, 2), shaken({"t_x": 26}, .7, 40, 9)]),
}
GROUPS = (IN, SPRINGS, PASS, LOOP)
ACTS = (PASS, LOOP)                                     # le texte y reste en place : il n'arrive ni ne part


def reverse(p):
    """Le même animateur à l'envers, pour une disparition : la première lettre arrivée est aussi la première partie"""
    a, b = p.get("start", 0), p.get("end", 100)
    turn = {k: [(1 - u, 100 - a - b - v if k == "t_decalage" else v) for u, v in reversed(L)] for k, L in p["keys"].items()}
    return {**p, "keys": turn, "shape": {UP: DOWN, DOWN: UP}.get(p.get("shape"), p.get("shape"))}


def tracks(style, out=False):
    _name, group, _long, L = RECIPES[style]
    return [reverse(p) for p in L] if out and group not in ACTS else L


def seconds(style, natural):
    """Sa durée ; natural : celle que demande la longueur du texte"""
    d = RECIPES[style][2]
    return natural * float(d[1:]) if isinstance(d, str) else d
