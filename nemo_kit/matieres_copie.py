"""Un calque copié a sa propre matière. Les lettres d'un texte animé ou en police variable la reçoivent d'un modificateur, pas du calque : sans ceci, la copie gardait la couleur de l'original."""


def cases(o):
    """Les cases qui peuvent tenir au calque. Pas celle des aplats d'un dessin : sa matière ne se voit jamais, et tenue par le calque elle passerait devant l'encre, qui a le même numéro quand le dessin n'a que des aplats"""
    return [s for i, s in enumerate(o.material_slots) if o.type != "GREASEPENCIL" or i != 1]      # 1 : paint.FILL


def suit(o, paires):
    """paires : {matière d'avant : la nouvelle}. Les modificateurs de ce calque suivent"""
    for m in o.modifiers:
        if m.type != "NODES" or m.node_group is None:
            continue
        for it in m.node_group.interface.items_tree:
            if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.socket_type == "NodeSocketMaterial":
                q = getattr(m.properties.inputs, it.identifier)
                if q.value in paires:
                    q.value = paires[q.value]
