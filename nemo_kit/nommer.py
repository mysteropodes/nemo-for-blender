"""Donner un nom à un calque, un dossier ou une compo posée ; les expressions qui le citent suivent"""
import bpy
from . import dossier, folders, noms_texte, precomp, renommer
from .comp_lien import title


def shown(o):
    """Ce que la ligne d'un calque représente : le dossier, pour le contrôle d'un dossier"""
    return dossier.folder_any(o) or o if precomp.is_ctl(o) else o


def name(x, s):
    """Rend vrai si le nom a changé. Vide : un texte reprend le nom de son contenu, les autres gardent le leur"""
    s = " ".join(s.split())
    if not s:
        if getattr(x, "type", "") != "FONT":
            return False
        old = x.name
        noms_texte.start(x)
        return x.name != old
    if s == title(x):
        return False
    if isinstance(x, bpy.types.Collection):
        k = precomp.ctl(x)
        x.name = s
        if k:                                           # les expressions citent un dossier par son contrôle
            renommer.rename([(k, x.name)])
        folders.settle(bpy.context.scene)
        return True
    noms_texte.stop(x)
    renommer.rename([(x, s)])
    return True


def ask(x):
    """Ouvre la saisie sur la ligne de la timeline. Rend faux si elle ne peut pas s'y montrer : il reste la boîte de dialogue"""
    return bpy.ops.nemo_kit.name_field("INVOKE_DEFAULT", name=x.name, folder=isinstance(x, bpy.types.Collection)) == {"RUNNING_MODAL"}
