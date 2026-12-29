"""Les réglages d'un animateur de texte : lesquels, et leur valeur"""
import json
from . import fx_table

KIND = "texte"
RANGE = ("t_debut", "t_fin", "t_decalage", "t_quantite", "t_haut", "t_bas")
WIG = ("t_vitesse", "t_correl")
PROPS = ("t_x", "t_y", "t_ech", "t_rot", "t_opacite", "t_approche", "t_couleur", "t_graisse", "t_chasse", "t_rx", "t_ry", "t_z", "t_flou", "t_hasard", "t_ex", "t_ey", "t_tire")
SUITE = {"t_tire": ("t_tdir", "t_tfond")}              # les réglages qui vont avec une propriété, montrés sous elle
AXES = {"t_graisse": "wght", "t_chasse": "wdth"}         # celles qui demandent une police variable
A_PART = {*AXES, "t_rx", "t_ry", "t_z", "t_flou", "t_hasard", "t_ex", "t_ey", "t_tire"}      # celles qui ont leurs propres nœuds : ceux de l'animateur, rangés dans les vieux projets, ne changent pas
SPEC = {q[0]: q for q in fx_table.FX[KIND][3]}


# ---------------------------------------------------------------- réglages d'un animateur
def get(o, i, name, default=0):
    return o.get(f"fx{i}_{name}", default)


def used(o, i):
    try:
        L = json.loads(get(o, i, "use", "[]"))          # une fois, pas une par propriété : les panneaux le demandent à chaque image
        return [p for p in PROPS if p in L]
    except (TypeError, ValueError):
        return []


def shown(o, i):
    """Réglages à montrer : le sélecteur, puis les propriétés qu'on a ajoutées"""
    return [SPEC[k] for k in RANGE + (WIG if get(o, i, "sel") else ()) + tuple(q for p in used(o, i) for q in (p, *SUITE.get(p, ())))]
