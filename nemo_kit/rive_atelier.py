"""L'atelier des calques Rive : un seul fil, à part, joue les .riv et écrit leurs images pendant qu'on travaille. Il ne touche jamais à Blender : il reçoit des parties
(rive_moteur.Partie) et rend le rang des images prêtes ; rive_calque les relève. Rien de Blender ici"""
import atexit
import threading
from collections import deque
from . import rive_moteur

_c = threading.Condition()
_attente, _faites, _fautes = {}, deque(), {}            # {calque: partie à jouer} ; (calque, rang, empreinte) à relever ; {calque: pourquoi cela n'a pas marché}
_etat = {"fil": None, "cours": None, "fin": False}


def confie(partie, voulues, tete):
    """Remplace ce que ce calque avait demandé. tete : l'image qu'on regarde, faite d'abord"""
    with _c:
        for q in (_etat["cours"], _attente.pop(partie.cle, (None,))[0]):
            if q is not None and q.cle == partie.cle:
                q.stop = True
        _fautes.pop(partie.cle, None)
        _attente[partie.cle] = partie, voulues, tete
        _etat["fin"] = False
        if _etat["fil"] is None or not _etat["fil"].is_alive():
            _etat["fil"] = threading.Thread(target=_travaille, name="Nemo Kit Rive", daemon=True)
            _etat["fil"].start()
        _c.notify_all()


def releve():
    """[(calque, rang, empreinte)] : les images prêtes depuis la dernière fois"""
    out = []
    while _faites:
        out.append(_faites.popleft())
    return out


def occupe(cle=None):
    with _c:
        q = _etat["cours"]
        return bool(q or _attente) if cle is None else cle in _attente or q is not None and q.cle == cle and not q.stop


def faute(cle):
    return _fautes.get(cle, "")


def attend():
    """Jusqu'à ce que tout soit écrit"""
    with _c:
        while (_etat["cours"] or _attente) and _etat["fil"].is_alive():
            _c.wait(.2)


def ferme():
    """Avant de quitter, ou de retirer le kit : le moteur ne doit pas être coupé en plein dessin"""
    with _c:
        _etat["fin"] = True
        _attente.clear()
        if _etat["cours"]:
            _etat["cours"].stop = True
        _c.notify_all()
    if _etat["fil"] is not None:
        _etat["fil"].join(10)
        _etat["fil"] = None


def _travaille():
    ouverts = {}                                        # {chemin: (marque, fichier)}, le dernier servi en dernier
    while True:
        with _c:
            while not _attente and not _etat["fin"]:
                _c.wait()
            if _etat["fin"]:
                break
            cle = next(iter(_attente))
            p, voulues, tete = _attente.pop(cle)
            _etat["cours"] = p
        try:
            m = rive_moteur.marque(p.path)
            if ouverts.get(p.path, (None,))[0] != m:
                if p.path in ouverts:
                    ouverts.pop(p.path)[1].ferme()
                ouverts[p.path] = m, rive_moteur.Fichier(p.path)
            ouverts[p.path] = ouverts.pop(p.path)
            while len(ouverts) > 4:
                ouverts.pop(next(iter(ouverts)))[1].ferme()
            faite = lambda i: _faites.append((p.cle, i, p.marques[i]))
            f = ouverts[p.path][1]
            for lot in ([i for i in voulues if i >= tete], [i for i in voulues if i < tete]):
                if not p.passe(f, lot, faite):
                    break
        except (RuntimeError, OSError) as e:
            _fautes[p.cle] = str(e)
        finally:
            with _c:
                _etat["cours"] = None
                _c.notify_all()
    for _m, f in ouverts.values():
        f.ferme()


atexit.register(ferme)
