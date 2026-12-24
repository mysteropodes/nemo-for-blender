"""Les colonnes de la timeline font partie d'une disposition : elle les note en se gardant, et les remet quand on y revient."""
from . import tl_colonnes


def note(d):
    """Écrit dans cette disposition les colonnes telles qu'elles sont à l'écran"""
    d["colonnes"] = tl_colonnes.lire()
    return d


def remet(d):
    """Les colonnes de cette disposition reviennent. Une disposition fournie, ou d'avant, n'en a pas : celles qu'on voit restent"""
    if d.get("colonnes"):
        tl_colonnes.poser(d["colonnes"])
    return d


def changees(a, b):
    """Les colonnes diffèrent-elles entre deux dispositions qui en ont noté ?"""
    return bool(a.get("colonnes") and b.get("colonnes")) and a["colonnes"] != b["colonnes"]
