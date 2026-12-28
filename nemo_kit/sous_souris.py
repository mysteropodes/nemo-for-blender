"""Quel volet est sous la souris, dans n'importe quelle fenêtre : pour tirer quelque chose d'un volet à l'autre"""
from . import floating


def under(context, x, y):
    """(fenêtre, zone, région, x, y dans la région) sous la souris, même dans une autre fenêtre que celle d'où l'on tire"""
    w, x, y = floating.sous(context.window, x, y)
    for a in w.screen.areas if w else ():
        if a.x <= x < a.x + a.width and a.y <= y < a.y + a.height:
            R = [r for r in a.regions if r.width > 1 and r.x <= x < r.x + r.width and r.y <= y < r.y + r.height]
            r = next((r for r in R if r.type != "WINDOW"), R[0] if R else None)
            return (w, a, r, x - r.x, y - r.y) if r else None
    return None
