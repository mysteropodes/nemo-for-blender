"""Les commentaires d'une compo, rangés dans le projet : les lire, les écrire, et ne pas les perdre quand on annule un geste. Leur forme est dans remarques.py."""
import bpy
from bpy.app.handlers import persistent
from . import remarques

KEY = "ak_remarques"                                    # sur la compo : la liste, en texte
_lues = {}                                              # {texte: liste} : la même n'est pas relue à chaque dessin
_tenues = {}                                            # {compo (son numéro dans Blender, qu'une annulation garde): texte} : ce que l'annulation ne doit pas reprendre
CHANGE = []                                             # appelés avec (compo, [commentaires changés]) quand on écrit ici ; le partage s'y inscrit


def de(s):
    """Les commentaires de cette compo, effacés compris"""
    t = s.get(KEY, "")
    if not isinstance(t, str) or not t:
        return []
    if t not in _lues:
        if len(_lues) > 20:
            _lues.clear()
        _lues[t] = remarques.lit(t)
    return _lues[t]


def ecrit(s, L, dit=True):
    """Range la liste dans la compo. dit : le faire savoir à ceux avec qui l'on travaille"""
    old = {r["id"]: r for r in de(s)}
    s[KEY] = t = remarques.ecrit(L)
    if len(t) > 2 ** 20:                                # une grosse liste ne reste pas en plusieurs versions
        _lues.clear()
    _tenues[s.session_uid] = s[KEY]
    if dit:
        new = [r for r in de(s) if old.get(r["id"]) != r]
        for f in CHANGE if new else ():
            f(s, new)
    redessine()


def pose(s, r, dit=True):
    """Ajoute un commentaire, ou réunit sa nouvelle version avec celle d'ici"""
    ecrit(s, remarques.reunis(de(s), [r]), dit)


def remplace(s, source, nouveaux):
    """Tous les commentaires d'une source, remplacés d'un coup (Kitsu les relit depuis son serveur)"""
    ecrit(s, remarques.remplace(de(s), source, nouveaux))


def trouve(s, i):
    return next((r for r in de(s) if r["id"] == i), None)


def redessine():
    wm = bpy.context.window_manager
    for w in wm.windows if wm else ():
        for a in w.screen.areas:
            if a.type in {"VIEW_3D", "DOPESHEET_EDITOR", "NLA_EDITOR"}:
                a.tag_redraw()


@persistent
def _annule(*_a):
    """Annuler un geste remet toute la compo comme avant, commentaires compris : on leur rend ce qu'ils disaient"""
    for s in bpy.data.scenes:
        t = _tenues.get(s.session_uid)
        if t is not None and s.get(KEY) != t:
            s[KEY] = t


def reprend(s, numeros):
    """Cette compo vient d'être refaite : elle retrouve les commentaires de celle qu'elle remplace"""
    for k in numeros:
        if k in _tenues:
            s[KEY] = _tenues[s.session_uid] = _tenues[k]


@persistent
def _ouvert(*_a):
    _tenues.clear()
    _lues.clear()


HOOKS = (("undo_post", _annule), ("redo_post", _annule), ("load_post", _ouvert))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).remove(f)
    _ouvert()
