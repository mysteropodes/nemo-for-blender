"""Garde une compo d'accord avec ses modèles 3D et son ambiance : un calque effacé, copié, posé dans une autre compo, une opacité qui s'anime.
Bouger ou repeindre un modèle ne demande rien."""
import bpy
from . import ambiance, matiere3d, modele3d_copie as copie, modele3d_temps as temps
from .decor_marques import MARQUE, modele
from .reperes import T, backstage, gesture, in_comp

_late, _vus = [], {}                                    # _vus : ce qui restait à faire quand l'historique a rendu ce projet ; on n'y retouche pas tant que rien d'autre ne change


def _aux_autres(s):
    """Les modèles copiés, qui partagent encore les matières de leur original"""
    vues, out = set(), []
    for o in s.objects:
        m = o.material_slots[0].material if modele(o) and o.material_slots else None
        m = m and m.get(matiere3d.DE, m)
        if m is not None and "ak_cp_de" not in o:
            if m in vues:
                out.append(o)
            vues.add(m)
    return out


def _separe(o):
    """Ses matières à lui : son mode de fusion et ses couleurs ne changent plus celles de l'autre"""
    if matiere3d.LIENS in o:
        matiere3d.deshabille(o)
    for q in o.material_slots:
        if q.material:
            q.material = q.material.copy()
    matiere3d.refait(o)


def _du(s):
    """Ce qu'il y a à accorder dans cette compo, en un texte. Vide : rien"""
    if s.library or not in_comp(s) or backstage(s):
        return ""
    out, a, w = [], ambiance.du(s), s.world
    if MARQUE not in s and (a is None and w is not None and ambiance.FAITE in w or a is not None and (w is None or w.get(ambiance.FAITE) != ambiance.signe(a, w))):
        out.append("ambiance")
    for o in s.objects:
        if modele(o) and o.library is None and copie.dossier(o) is not None:
            if temps.en_retard(o, s):
                out.append(o.name)
            if matiere3d.recette(o, matiere3d.porteur(o)) != matiere3d._portee(o):
                out.append(o.name + " mat")
    return " ".join(out + [o.name + " copie" for o in _aux_autres(s)])


def accorde(s):
    """→ a-t-on changé quelque chose ?"""
    if not _du(s):
        return False
    ambiance.accorde(s)
    temps.accorde(s)
    for o in _aux_autres(s):
        _separe(o)
    for o in [o for o in s.objects if modele(o)]:
        if matiere3d.recette(o, matiere3d.porteur(o)) != matiere3d._portee(o):
            matiere3d.refait(o)
    return True


def menage():
    """Ce que plus aucun calque ne montre"""
    copie.menage()
    matiere3d.menage()


def _later():
    x = bpy.context
    if gesture() or x.mode != "OBJECT" or bpy.app.is_job_running("RENDER") or x.screen and x.screen.is_animation_playing:
        return .3
    _late.clear()
    W = x.window_manager.windows
    L = [s for s in {w.scene for w in W} if (d := _du(s)) and _vus.get(s.name) != d]
    jeter = _a_jeter()
    if not L and (not jeter or _vus.get("") == jeter):
        return None
    with x.temp_override(window=x.window or W[0]):
        for s in L:
            _vus.pop(s.name, None)
            accorde(s)
        menage()
        bpy.ops.ed.undo_push(message="Modèle 3D")       # un changement sans étape à lui ferait tomber Blender à l'annulation
        if T():
            T().redraw()
    return None


def _a_jeter():
    return " ".join(c.name for c in copie.inutiles())


def _concerne():
    return any(copie.MODELE in c for c in bpy.data.collections) or any(ambiance.FAITE in w for w in bpy.data.worlds)


@bpy.app.handlers.persistent
def _watch(*_a):
    if not bpy.app.background and not _late and _concerne():
        _late.append(1)
        bpy.app.timers.register(_later, first_interval=.2)


@bpy.app.handlers.persistent
def _loaded(*_a):
    _late.clear()
    _vus.clear()
    _watch()


@bpy.app.handlers.persistent
def _undone(*_a):
    _late.clear()
    _vus.clear()
    if _concerne():
        _vus.update({s.name: d for s in bpy.data.scenes if (d := _du(s))})
        _vus[""] = _a_jeter()


@bpy.app.handlers.persistent
def _before(*_a):
    """Avant un rendu ou un enregistrement : tout est d'accord"""
    if bpy.context.mode == "OBJECT" and _concerne():
        for s in list(bpy.data.scenes):
            accorde(s)


HOOKS = (("depsgraph_update_post", _watch), ("undo_post", _undone), ("redo_post", _undone), ("load_post", _loaded))
FIRST = ("render_init", "save_pre")


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)
    for h in FIRST:
        getattr(bpy.app.handlers, h).insert(0, _before)


def unregister():
    for h, f in (*HOOKS, *((h, _before) for h in FIRST)):
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    if bpy.app.timers.is_registered(_later):
        bpy.app.timers.unregister(_later)
