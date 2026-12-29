"""Les réglages d'un animateur de texte : lesquels, et leur valeur"""
import json
from . import fx_table

KIND = "texte"
RANGE = ("t_debut", "t_fin", "t_decalage", "t_quantite", "t_haut", "t_bas")
WIG = ("t_vitesse", "t_correl")
PROPS = ("t_x", "t_y", "t_ech", "t_rot", "t_opacite", "t_approche", "t_couleur", "t_graisse", "t_chasse")
AXES = {"t_graisse": "wght", "t_chasse": "wdth"}         # celles qui demandent une police variable
SPEC = {q[0]: q for q in fx_table.FX[KIND][3]}


# ---------------------------------------------------------------- réglages d'un animateur
def get(o, i, name, default=0):
    return o.get(f"fx{i}_{name}", default)


def used(o, i):
    try:
        return [p for p in PROPS if p in json.loads(get(o, i, "use", "[]"))]
    except (TypeError, ValueError):
        return []


def shown(o, i):
    """Réglages à montrer : le sélecteur, puis les propriétés qu'on a ajoutées"""
    return [SPEC[k] for k in RANGE + (WIG if get(o, i, "sel") else ()) + tuple(used(o, i))]
