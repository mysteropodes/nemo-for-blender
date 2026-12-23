"""Lire un gros fichier sans le charger en entier, et le rendre aussitôt lu.
Sous Windows, tant qu'un programme le tient ouvert ainsi, Photoshop ne peut plus l'enregistrer."""
import gc
import mmap


def _rend(d):
    for _ in range(2):
        try:
            d.close()
            return
        except BufferError:                             # un morceau d'image le regarde encore
            gc.collect()


def pendant(path, do, vide):
    """do(contenu) → son résultat. vide : ce qu'on dit d'un fichier sans rien dedans"""
    try:
        with open(path, "rb") as f:
            d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    except ValueError:
        raise ValueError(vide) from None
    out = faute = None
    try:
        out = do(d)
    except ValueError as e:
        faute = str(e)                                  # l'erreur elle-même garderait le fichier : seuls ses mots sortent
    _rend(d)
    if faute is not None:
        raise ValueError(faute)
    return out
