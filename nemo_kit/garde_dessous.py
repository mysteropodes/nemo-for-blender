"""Garder la transparence du dessous : le calque ne se voit que là où il y a déjà une image sous lui. Rangé à côté du mode de fusion, sur la matière ou le dossier"""
from .fusion_modes import NAMES
from .fusion_ordre import GARDE


def on(x):
    return GARDE in x


def change(x, oui):
    if oui:
        x[GARDE] = 1
    else:
        x.pop(GARDE, None)
    x.ak_mode = x.ak_mode                               # le mode se repose : modes_ui.py refait la matière et met la compo au calcul d'After


def nom(x):
    """Le mode, tel que la timeline l'écrit"""
    n = NAMES.get(x.ak_mode, "Normal")
    return f"{n} · T" if on(x) else n
