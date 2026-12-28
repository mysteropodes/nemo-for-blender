"""« Dessin au curseur » suit ses dessins quand ils changent d'image, d'où que vienne le déplacement (appelé par anim2d)"""
import bpy
from . import fx_pile


def slider(o, move, at=None):
    """Dessin au curseur : son premier et son dernier dessin restent les mêmes dessins. at(f) : où va n'importe quelle image, quand toute la compo change de cadence"""
    d = {b - a for a, b in move.items()}
    for q in bpy.data.objects:
        if q.data == o.data:
            for i, kind, _on in fx_pile.stack(q):
                for n in (fx_pile.prop(i, "a"), fx_pile.prop(i, "b")) if kind == "turn" else ():
                    if n in q:
                        q[n] = float(at(q[n]) if at else q[n] + min(d) if len(d) == 1 else move.get(round(q[n]), q[n]))
            q.update_tag()
