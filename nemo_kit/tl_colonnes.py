"""Les colonnes de la timeline telles que l'utilisateur les a réglées : masquées, élargies, déplacées. Le choix vaut pour tous les projets.
« lire » et « poser » donnent et remettent tout le réglage d'un coup, pour une disposition enregistrée"""
from . import col_places, fichiers, langue, tl_places
from .col_places import GONE, ORDER, TIMES
from .units import T

FILE = "colonnes.json"
IN, OUT = {"fr": ("Entrée", "Sortie"), "zh": ("入点", "出点")}.get(langue.LANGUE, ("In", "Out"))      # ailleurs, « Entrée » est la touche et « Sortie » celle du rendu
COLS = [("NUM", "Numéro"), ("LABEL", "Étiquette"), ("SHY", "Timide"), ("OPTIONS", "Options fx, flou, 3D"), ("MODE", "Mode"), ("MATTE", "Cache"), ("PARENT", "Parent et lien"),
        ("IN", IN), ("OUT", OUT), ("DUR", "Durée"), ("STRETCH", "Étirement")]
SHY = col_places.FIXED["SHY"]                           # largeur de la colonne du fantôme
AWAY = -1000                                            # place d'une colonne masquée : hors de la liste, rien ne s'y dessine ni ne s'y clique
BASE = 129                                              # place du nom quand le numéro et l'étiquette sont là
hidden = set(TIMES)
widths = {}                                             # {colonne : largeur choisie, en points} ; une colonne absente garde sa largeur d'origine
order = list(ORDER)


# ---------------------------------------------------------------- places
def place():
    """Colonnes de gauche : ce qui est masqué laisse sa place au nom"""
    a = 16 if "LABEL" in hidden else 0
    b = a + (17 if "NUM" in hidden else 0)
    tl_places.LABEL, tl_places.NUM = AWAY if "LABEL" in hidden else 65, AWAY if "NUM" in hidden else 92 - a
    tl_places.TWIRL, tl_places.TYPE, tl_places.NAME = 81 - a, 116 - b, BASE - b
    tl_places.WATCH, tl_places.PROP, tl_places.LINK, tl_places.VALUE = 104 - b, 116 - b, 208 - b, 222 - b


def slots(region):
    """[(colonne, gauche, droite)] de gauche à droite, le nom d'abord"""
    return col_places.slots(region.width, T().px, hidden, widths, order, BASE, tl_places.NAME)


def least(S):
    """{colonne : plus petite largeur, en pixels}"""
    u = T().px
    return {"NAME": min(S[0][2], u(tl_places.NAME + col_places.NAME)), **{k: min(x1 - x0, u(col_places.LEAST[k])) for k, x0, x1 in S if k in col_places.LEAST}}


def cols(region):
    """Où tombe chaque colonne de droite : son bord gauche, et « pw », « modew », « mw », « tw » pour les largeurs. Une colonne absente n'y est pas, sauf « parent », loin hors de la liste"""
    u, S = T().px, slots(region)
    at = {k: (x0, x1) for k, x0, x1 in S}
    out = {"slots": S, "name": S[0][2], "end": region.width - sum(x1 - x0 for k, x0, x1 in S if k in TIMES), "parent": GONE, "pw": 0, "tw": {k: x1 - x0 for k, x0, x1 in S if k in TIMES}}
    out.update({k: at[k][0] for k in TIMES if k in at})
    if "PARENT" in at:
        out["parent"], out["pw"] = at["PARENT"][0], at["PARENT"][1] - at["PARENT"][0]
    if "MATTE" in at:
        out["matte"], out["mw"] = at["MATTE"][0], at["MATTE"][1] - at["MATTE"][0]
    if "MODE" in at:
        out["mode"], out["modew"] = at["MODE"][0], at["MODE"][1] - at["MODE"][0] - u(6)
    if "OPTIONS" in at:
        r = at["OPTIONS"][1]
        out.update(fx=r - u(51), blur=r - u(32), cube=r - u(13))
    if "SHY" in at:
        out["shy"] = at["SHY"][1] - u(SHY / 2)
    out["cache"] = out.get("matte", out["parent"] if "PARENT" in at else out["end"] - u(col_places.WIDE["PARENT"]))       # ligne d'un cache : son calque se lit ici
    out["cross"] = out.get("matte", GONE) + out.get("mw", 0) + u(8)       # la croix qui retire un cache, juste après sa case
    out["whip"] = out["parent"] + u(8)                  # le fil d'une propriété : dans la colonne Parent, sauf si ses valeurs s'y écrivent déjà
    if "PARENT" in at and out["parent"] < u(tl_places.VALUE + 70):
        out["whip"] = region.width - u(11)
    return out


def slot(c, mx):
    """Colonne de droite sous la souris, d'après les places rendues par « cols » ; « NAME » pour tout ce qui est à gauche"""
    return next((k for k, x0, x1 in c["slots"] if x0 <= mx < x1), "NAME")


def lacks(c, k):
    """Colonne cochée, mais la liste est trop étroite pour elle"""
    return k not in hidden and k not in ("NUM", "LABEL") and all(q[0] != k for q in c["slots"])


def at(region, mx):
    """Colonne sous la souris, ou rien"""
    u = T().px
    k = next((k for k, x0, x1 in slots(region) if x0 <= mx < x1), "")
    if k != "NAME":
        return k
    if abs(mx - u(tl_places.LABEL)) <= u(8):
        return "LABEL"
    return "NUM" if "NUM" not in hidden and u(tl_places.NUM - 5) <= mx < u(tl_places.TYPE - 8) else ""


# ---------------------------------------------------------------- le réglage : le changer, le garder
def lire():
    """Tout le réglage des colonnes, prêt à ranger dans un fichier"""
    return {"masquees": sorted(hidden), "largeurs": {k: widths[k] for k in ORDER if k in widths}, "ordre": list(order)}


def poser(d, garde=True):
    """Remet un réglage rendu par « lire ». Ce qui manque reprend son état d'origine : les fichiers d'avant les largeurs se lisent donc tels quels"""
    if not isinstance(d, dict) or not isinstance(d.get("masquees"), list):
        return False
    hidden.clear()
    hidden.update({k for k, _n in COLS} & {str(q) for q in d["masquees"]})
    widths.clear()
    widths.update(col_places.tidy(d.get("largeurs")))
    order[:] = col_places.sort([str(q) for q in d["ordre"]] if isinstance(d.get("ordre"), list) else ORDER)
    place()
    if garde:
        save()
    return True


def save():
    try:
        fichiers.keep(FILE, lire())
    except OSError:                                     # dossier en lecture seule : le choix vaut jusqu'à la fermeture
        pass
    if T():
        T().redraw()


def show(new):
    """Affiche tout sauf ces colonnes, et le retient"""
    hidden.clear()
    hidden.update(new)
    place()
    save()


def keep_sizes(size):
    """Retient la largeur de chaque colonne affichée, donnée en pixels"""
    k = T().ui_scale()
    widths.update({q: round(v / k, 2) for q, v in size.items() if q in col_places.LEAST})


def load():
    poser(fichiers.store(FILE, None)[1], False) or place()
