"""Nemo Kit s'est appelé After Kit jusqu'à la 0.5 : ses projets, ses réglages et ses boutons d'alors restent bons."""
import os
import shutil
import bpy
from bpy.app.handlers import persistent
from . import units

OLD, NEW = "After Kit", "Nemo Kit"


@persistent
def projects(*_a):
    """Les groupes de nœuds d'un ancien projet prennent le nouveau nom : les effets s'y retrouvent"""
    for g in bpy.data.node_groups:
        if g.name.startswith(OLD) and g.library is None and NEW + g.name[len(OLD):] not in bpy.data.node_groups:
            g.name = NEW + g.name[len(OLD):]


@persistent
def spaces(*_a):
    """L'espace « After » du kit s'appelle « Motion » depuis la 0.6 : celui d'un ancien projet, ou du fichier de démarrage, prend ce nom"""
    L = bpy.data.workspaces
    w = L.get(units.OLD_SPACE)
    if w and units.SPACE not in L and units.ours(w):
        w.name = units.SPACE
    w = L.get(units.SPACE)
    if w and not w.get("ak_espace") and units.ours(w):
        w["ak_espace"] = True


def _files():
    new = bpy.utils.extension_path_user(__package__, create=True)
    old = os.path.join(os.path.dirname(new), "after_kit")
    if os.path.isdir(old) and not os.listdir(new):
        shutil.copytree(old, new, dirs_exist_ok=True)
        for d, _dirs, names in os.walk(new):                # boutons et préréglages citent des commandes par leur nom
            for n in (n for n in names if n.endswith(".json")):
                p = os.path.join(d, n)
                with open(p, encoding="utf-8") as f:
                    s = f.read()
                if "after_kit" in s:
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(s.replace("after_kit", "nemo_kit"))


def _font():
    """La police de l'interface était dans le dossier de l'ancienne extension"""
    from .theme import FONT
    v = bpy.context.preferences.view
    if v.font_path_ui != FONT and v.font_path_ui.endswith(os.path.join("fonts", "Manrope-Regular.ttf")):
        v.font_path_ui = FONT


def _late():
    projects()
    spaces()
    _font()
    return None


def register():
    try:
        _files()
    except (OSError, ValueError) as e:
        print("Nemo Kit, anciens réglages :", e)
    bpy.app.handlers.load_post[:0] = (projects, spaces)
    bpy.app.timers.register(_late, first_interval=.05)


def unregister():
    for f in (projects, spaces):
        if f in bpy.app.handlers.load_post:
            bpy.app.handlers.load_post.remove(f)
    if bpy.app.timers.is_registered(_late):
        bpy.app.timers.unregister(_late)
