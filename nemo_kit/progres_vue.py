"""Le petit panneau en bas de la vue pendant un outil : un titre, une aide, une barre d'avancement"""
import math
from .gfx import Pen, text
from .reperes import T
from .rulers import rgb
from .style import ACCENT, BG, DIM, TEXT, rgb as encre


def montre(r, titre, aide="", part=None, large=340):
    """r : la région ; part : de 0 à 1 pendant un calcul, ou None"""
    p, px = Pen(), T().px
    w, h = px(large), px(52)
    x, y = (r.width - w) / 2, px(24)
    p.rect(x, y, x + w, y + h, rgb(BG), px(10), rgb(DIM, .35), 1)
    if part is not None:
        p.rect(x + px(16), y + px(12), x + w - px(16), y + px(16), rgb(DIM, .3), px(2))
        p.rect(x + px(16), y + px(12), x + px(16) + (w - px(32)) * max(part, .01), y + px(16), rgb(ACCENT), px(2))
    p.flush()
    text(x + px(16), y + px(28), titre, px(12), encre(TEXT))
    if part is None:
        text(x + px(16), y + px(11), aide, px(10), encre(DIM))
    else:
        text(x + w - px(16), y + px(28), f"{math.floor(part * 100)} %  ·  {aide}", px(11), encre(DIM), right=True)
