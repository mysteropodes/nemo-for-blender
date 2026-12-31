"""Les images de l'effet Feu : ce que le fluide a calculé, rangé en trois couches dans un JPEG. Rien de Blender ici.
En haut, sur toute la largeur : la chaleur (rouge), la fumée (vert), le relief de la flamme (bleu). En dessous, quatre fois plus petit : le halo."""
import numpy as np
from .fx_feu_fluide import F, lisse, posee
from .fx_feu_foyer import floue

CHAUD, PETIT = 1.6, 4                                   # la chaleur la plus forte ; combien de fois le halo est plus petit
VOILE = .55                                             # la fumée la plus épaisse


def _pente(g, axe):
    p = np.pad(g, 2, "edge")
    return p[2:-2, 4:] - p[2:-2, :-4] if axe else p[4:, 2:-2] - p[:-4, 2:-2]


def _halo(q):
    """La lumière que la flamme jette autour d'elle : trois flous l'un dans l'autre"""
    h, w = (n // PETIT for n in q.shape)
    g = q[:h * PETIT, :w * PETIT].reshape(h, PETIT, w, PETIT).mean((1, 3), dtype=np.float32)
    g, out, u = lisse(F(.18), F(.9), g) * F(1.0), 0, h / 200
    for n, k in ((2, .34), (7, .38), (20, .40)):
        g = floue(g, max(1, round(n * u)))
        out = out + g * F(k)
    return out


def bas(h):
    """Lignes que prend le halo sous une image de h lignes"""
    return h // PETIT


def feuille(chaud, fume):
    """→ hauteur × largeur × 3, de 0 à 255"""
    H, W = chaud.shape
    chaud = posee(chaud)                                # chaque pas de calcul laisse une ride très fine, qui se voit dans les aplats
    relief = np.clip((_pente(chaud, 1) * F(.4) - _pente(chaud, 0) * F(.9)) * F(1.8), -.35, .4)
    pli = 1 - np.exp(-np.hypot(_pente(fume, 0), _pente(fume, 1)) * F(9))
    voile = np.clip((1 - np.exp(-fume * F(1.5))) * (F(.30) + F(.42) * pli), 0, VOILE) / F(VOILE)
    out = np.zeros((H + bas(H), W, 3), F)
    out[:H, :, 0], out[:H, :, 1] = np.sqrt(np.clip(chaud / F(CHAUD), 0, 1)), np.sqrt(voile)      # la racine garde plus de nuances là où c'est faible
    out[:H, :, 2] = (relief + F(.35)) / F(.75)
    g = np.sqrt(np.clip(_halo(chaud), 0, 1))
    out[H:H + g.shape[0], :g.shape[1]] = g[..., None]
    return out * F(255)
