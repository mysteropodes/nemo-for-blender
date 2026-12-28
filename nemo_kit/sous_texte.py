"""Les effets qui dessinent sous un texte d'après la place de ses lettres : la Boîte et le Soulignement. Ce que la pile leur demande, sans savoir lequel des deux répond"""
from . import boite_pose, souligne, souligne_pose, souligne_table

SOCKETS = {**boite_pose.SOCKETS, souligne_table.KIND: souligne.SOCKETS}
LINE = souligne_table.KIND
cuts, landed, landmarks = boite_pose.cuts, boite_pose.landed, boite_pose.landmarks


def boxes(o):
    return boite_pose.boxes(o) + souligne_pose.lines(o)


def follow(o):
    a, b = boite_pose.follow(o), souligne_pose.follow(o)
    return a or b


def recipe(o, i, kind):
    return souligne_pose.recipe(o, i) if kind == LINE else boite_pose.recipe(o, i, kind)


def given(o, i, kind, paint, strokes):
    """paint(sorte) : la matière de ce que l'effet dessine"""
    return souligne_pose.given(o, i, lambda: paint(LINE)) if kind == LINE else boite_pose.given(o, i, kind, lambda: paint("boite"), strokes)
