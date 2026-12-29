"""Un calque en lignes pour le moteur : sa forme, ses matières, et sous elle ses ombres et ses lueurs. Une ligne dit quoi dessiner ; ce qui bouge est une fonction, relue à chaque image."""
import math
try:
    from . import lit_flou_image, refus
    from .lit_matieres import PX, Habit
    from .moteur import FERME, FLOU, GARDE, LUEUR, LUMIERE, OUVRE, PLEIN
except ImportError:                                     # lancé par un script, hors d'un paquet
    import lit_flou_image
    import refus
    from lit_matieres import PX, Habit
    from moteur import FERME, FLOU, GARDE, LUEUR, LUMIERE, OUVRE, PLEIN

HALOS = ("shadow", "glow", "blur")                      # dessinés par le moteur ; tout autre effet passe par la forme ou la matière que Blender en tire
RAYON = {"shadow": "lissage", "glow": "rayon", "blur": "rayon"}


class Ligne:
    """qui : l'objet dont elle prend la place, None pour l'image entière. rayon, decale : des fonctions, ou None"""

    def __init__(self, genre, qui=None, forme=0, mode=0, opacite=None, couleur=None, rayon=None, decale=None, peinture=0, vif=False):
        self.genre, self.qui, self.forme, self.mode, self.peinture, self.vif = genre, qui, forme, mode, peinture, vif
        self.opacite, self.couleur, self.rayon, self.decale = opacite or (lambda: 1.0), couleur or (lambda: (1.0, 1.0, 1.0)), rayon, decale


def ouvre(mode=0, opacite=None):
    return Ligne(OUVRE, mode=mode, opacite=opacite)


def ferme():
    return Ligne(FERME)


def reglage(o, i, nom):
    """Un réglage d'effet, relu à chaque image"""
    k = refus.kit("fx_pile").prop(i, nom)
    if k not in o:
        refus.non(f"réglage d'effet absent ({k})", o)
    return lambda: float(o[k])


def halos(o):
    """[(numéro, sorte, module de l'effet)] que le moteur dessine lui-même"""
    fine, out = refus.kit("fx_flou").fine, []
    photo = lit_flou_image.image(o) and lit_flou_image.flous(o)      # ces flous-là sont dans sa matière
    for i, k, actif, chez in refus.kit("fx_pile").full(o):
        if actif and k in HALOS and not (photo and i in photo):
            if not fine(o, i, chez):
                refus.non(f"effet {k} d'un ancien projet (qualité d'avant la 0.8.7)", o)
            m = next((m for m in o.modifiers if m.name.endswith(f" {i}") and m.type == "NODES" and m.node_group and "Halo fin" in m.node_group.name), None)
            if m is None:
                refus.non(f"effet {k} monté autrement", o)
            out.append((i, k, m))
    return out


def _matiere(m):
    """La matière qu'un effet donne à son halo"""
    for it in m.node_group.interface.items_tree:
        if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == "Matière 2":
            return getattr(m.properties.inputs, it.identifier).value
    return None


def _decale(o, i):
    d, t = reglage(o, i, "distance"), reglage(o, i, "direction")
    return lambda: (math.sin(math.radians(t())) * d() / PX, math.cos(math.radians(t())) * d() / PX)


def lignes(compo, o, morceaux, silhouette):
    """Les lignes d'un calque, du bas vers le haut, sans son mode de fusion ni ses caches. silhouette : le numéro de sa forme entière"""
    H, out = halos(o), []
    flou = next(((i, m) for i, k, m in H if k == "blur"), None)
    for i, k, m in sorted((h for h in H if h[1] != "blur"), key=lambda h: h[1] != "shadow"):
        habit = Habit(o, morceaux[0], _matiere(m), True)
        if habit.peint:
            refus.non("ombre ou lueur en dégradé", o)
        r = reglage(o, i, RAYON[k])
        out.append(Ligne(FLOU if k == "shadow" else LUEUR, o, silhouette(), LUMIERE if habit.ajoute else 0, habit.force if habit.ajoute else habit.opacite, habit.teinte,
                         lambda r=r: r() / PX, _decale(o, i) if k == "shadow" else None, vif=True))
    traits = refus.kit("fx_pile").stack(o)
    traits = {i for i, k, actif in traits if actif and k in {"stroke", "tube"}}
    for n, q in enumerate(morceaux):
        adouci = flou is not None and not (traits and n)          # un contour reste net par-dessus le flou
        habit = Habit(o, q, None, adouci)
        if habit.ajoute:
            refus.non("matière qui s'ajoute à ce qui est dessous", o)
        p = compo.peins(o, q, habit) if habit.peint else 0
        vif = habit.anime or bool(refus.courbes(o))
        base = dict(opacite=habit.opacite, couleur=habit.teinte, vif=vif)
        if not adouci:
            out.append(Ligne(PLEIN, o, q.numero, peinture=p, **base))
            continue
        r = reglage(o, flou[0], "rayon")
        bord = dict(rayon=lambda r=r: r() / PX)
        if not p:
            out.append(Ligne(FLOU, o, q.numero, **{**base, "vif": True}, **bord))
        else:                                           # une couleur qui varie : le halo en découpe un aplat plus grand
            out += [ouvre(), Ligne(PLEIN, o, compo.aplat(q), peinture=p, **base), Ligne(FLOU, o, q.numero, GARDE, vif=True, **bord), ferme()]
    return out
