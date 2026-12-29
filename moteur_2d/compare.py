"""L'image du moteur contre celle du kit : python3 compare.py <dossier du moteur> <dossier de référence> [écart.png]
Le bord d'un calque dépend du lissage de chaque moteur ; le reste doit être le même à une ou deux nuances près. Il faut Pillow."""
import os
import sys
import numpy as np
from PIL import Image


def lit(p):
    """Une image à fond transparent se compare posée sur du noir, comme le kit l'enregistre sans transparence"""
    a = np.asarray(Image.open(p).convert("RGBA")).astype(np.float32)
    return np.rint(a[..., :3] * a[..., 3:] / 255).astype(np.int16)


def bords(a):
    """Les pixels qui touchent un changement de couleur"""
    out = np.zeros(a.shape[:2], bool)
    for axe in (0, 1):
        d = np.abs(np.diff(a, axis=axe)).max(-1) > 3
        for cote in ((0, 1), (1, 0)):
            out |= np.pad(d, [cote if i == axe else (0, 0) for i in (0, 1)])
    return out


def mesure(a, b):
    e, c = np.abs(a - b).max(-1), bords(a) | bords(b)
    q = lambda s: f"{100 * (e > s).mean():.3f} %"
    return e, f"moyen {np.abs(a - b).mean():.3f}  hors des bords : max {e[~c].max()}  bords : {100 * c.mean():.1f} % de l'image, max {e[c].max() if c.any() else 0}  plus de 8 : {q(8)}  plus de 32 : {q(32)}"


if __name__ == "__main__":
    ici, la, *image = sys.argv[1:]
    pire = 0
    for n in sorted(os.listdir(la)):
        base = n.replace("_64.png", ".png")
        if not n.endswith(".png") or not os.path.exists(os.path.join(ici, base)):
            continue
        e, dit = mesure(lit(os.path.join(ici, base)), lit(os.path.join(la, n)))
        print(f"{n:28} {dit}")
        if image and e.mean() > pire:
            pire = e.mean()
            Image.fromarray(np.uint8(np.clip(e * 8, 0, 255))).save(image[0])
