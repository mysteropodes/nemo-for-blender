"""Modes de fusion d'Adobe et du web → ceux de Nemo Kit. La liste suit celle de fusion_modes.py : un mode ajouté là-bas est pris ici sans rien changer."""
from .fusion_modes import ORDER

NAMES = {"NORMAL": "Normal", "MULTIPLY": "Produit", "SCREEN": "Superposition", "ADD": "Addition", "OVERLAY": "Incrustation", "DARKEN": "Obscurcir", "LIGHTEN": "Éclaircir", "COLOR_DODGE": "Densité couleur -", "COLOR_BURN": "Densité couleur +",
         "LINEAR_BURN": "Densité linéaire +", "HARD_LIGHT": "Lumière crue", "SOFT_LIGHT": "Lumière tamisée", "VIVID_LIGHT": "Lumière vive", "LINEAR_LIGHT": "Lumière linéaire", "PIN_LIGHT": "Lumière ponctuelle", "HARD_MIX": "Mélange maximal",
         "DIFFERENCE": "Différence", "EXCLUSION": "Exclusion", "SUBTRACT": "Soustraction", "DIVIDE": "Division", "HUE": "Teinte", "SATURATION": "Saturation", "COLOR": "Couleur", "LUMINOSITY": "Luminosité", "DISSOLVE": "Dissoudre",
         "DARKER_COLOR": "Couleur plus sombre", "LIGHTER_COLOR": "Couleur plus claire"}
SAME = {"COLOR_DODGE": ("DODGE",), "COLOR_BURN": ("BURN",), "LUMINOSITY": ("VALUE",), "HARD_LIGHT": ("HARDLIGHT",), "SOFT_LIGHT": ("SOFTLIGHT",)}      # autres écritures possibles dans fusion_modes.py
NEAR = {"DARKEN": "MULTIPLY", "COLOR_BURN": "MULTIPLY", "LINEAR_BURN": "MULTIPLY", "DARKER_COLOR": "MULTIPLY", "LIGHTEN": "SCREEN", "COLOR_DODGE": "ADD", "LIGHTER_COLOR": "SCREEN"}


def pick(mode):
    """→ (mode utilisable, remarque ou « »)"""
    have = set(ORDER)
    for k in (mode, *SAME.get(mode, ())):
        if k in have:
            return k, ""
    near = NEAR.get(mode, "NORMAL")
    near = near if near in have else "NORMAL"
    return near, f"mode de fusion « {NAMES.get(mode, str(mode)[:20])} », remplacé par « {NAMES[near]} »"
