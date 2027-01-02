"""Les fils qui arrivent à une prise. Blender relit tous ceux du groupe à chaque question, et une matière du kit en a des centaines : ouvrir une compo lui demandait dix fois plus de temps que le reste.
Ici, chaque groupe ne se relit qu'une fois par compo ouverte."""
_groupes = {}                                           # {groupe: (combien de fils, {prise d'arrivée: les siens})}


def oublie():
    """Une compo s'ouvre ou se ferme : les matières ont pu changer"""
    _groupes.clear()


def fils(prise):
    """Comme prise.links, pour une prise d'entrée"""
    nt = prise.id_data
    L, cle = nt.links, nt.as_pointer()
    q = _groupes.get(cle)
    if q is None or q[0] != len(L):
        D = {}
        for l in L:
            D.setdefault(l.to_socket.as_pointer(), []).append(l)
        for M in D.values():
            if len(M) > 1:
                M.sort(key=lambda l: l.multi_input_sort_id, reverse=True)
        q = _groupes[cle] = len(L), D
    return q[1].get(prise.as_pointer(), ())
