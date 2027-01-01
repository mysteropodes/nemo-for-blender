"""L'aperçu sur le disque : le nom d'une image qui vaut encore à la prochaine ouverture du projet. Le même que sa clé en mémoire (apercu_cles.py), avec les noms des éléments au lieu de leurs numéros,
la version du kit, celle de Blender, la carte graphique, et la date des fichiers montrés. Dans le doute, pas de nom : l'image ne va pas sur le disque."""
import os
import time
import bpy
from . import apercu_cles, film_marques

SUITE = 4000                                            # au-delà, regarder la date de chaque fichier d'une suite d'images coûterait plus que le cache ne rapporte
_etat = {"ouvert": time.time(), "monde": None}
_vus = {}                                               # {élément: (combien de fois on a demandé de relire, date de son fichier la première fois)}


def neuf():
    """Un projet s'ouvre : ses fichiers viennent d'être lus"""
    _etat["ouvert"] = time.time()
    _vus.clear()


def _monde():
    """Ce qui change l'image sans être dans le projet"""
    if _etat["monde"] is None:
        import gpu
        kit = sorted((e.name, e.stat().st_size, int(e.stat().st_mtime)) for e in os.scandir(os.path.dirname(__file__)) if e.is_file())      # pas son numéro : deux essais d'une même version peuvent dessiner autrement
        _etat["monde"] = repr((apercu_cles.bref(kit), bpy.app.version_string, bpy.app.build_hash, gpu.platform.vendor_get(), gpu.platform.renderer_get(), gpu.platform.version_get()))
    return _etat["monde"]


def _suite(p):
    """La plus récente date des images rangées à côté de celle-ci, leur nombre et leur poids"""
    fin, n, poids, date = os.path.splitext(p)[1].lower(), 0, 0, 0
    for e in os.scandir(os.path.dirname(p)):
        if e.name.lower().endswith(fin):
            q = e.stat()
            n, poids, date = n + 1, poids + q.st_size, max(date, q.st_mtime_ns)
            if n > SUITE:
                return None
    return date, poids, n


def _fichier(x):
    """La date du fichier de cet élément ; 0 s'il n'en a pas. None : il a changé depuis que Blender l'a lu, ou on ne sait pas"""
    if getattr(x, "packed_file", None) or not getattr(x, "filepath", ""):
        return 0
    p = bpy.path.abspath(x.filepath, library=x.library)
    if not os.path.isabs(p) or getattr(x, "source", "") in {"GENERATED", "VIEWER"}:
        return 0                                        # la police de Blender
    try:
        if getattr(x, "source", "") in {"SEQUENCE", "TILED"} or getattr(x, "is_sequence", False):
            q = _suite(p)
        else:
            s = os.stat(p)
            q = s.st_mtime_ns, s.st_size, 1
    except OSError:
        q = 0, 0, 0
    if q is None or q[0] > _etat["ouvert"] * 1e9:
        return None
    n = apercu_cles.relus()
    vu = _vus.get(x.session_uid)
    if vu is None or vu[0] != n:
        vu = _vus[x.session_uid] = n, q
    return q if vu[1] == q else None


def _emballe(x):
    """Ce qui est rangé dans le projet lui-même : son contenu"""
    f = getattr(x, "packed_file", None)
    return apercu_cles.bref(f.data) if f else 0


def cles(scene, vl, a, b, vue):
    """{image: nom durable} de a à b. Les images dont on doute n'y sont pas"""
    X, todo = {}, [scene, *scene.objects, *film_marques.mondes(scene)]
    while todo:
        x = todo.pop()
        f = apercu_cles.fiche(x.session_uid)
        if f and x.session_uid not in X:
            X[x.session_uid] = x
            todo.extend(f.refs)
    noms = {k: (x.bl_rna.identifier, x.name_full) for k, x in X.items()}
    autres = {s.session_uid: s.name_full for s in bpy.data.scenes}
    dehors = {}

    def mot(k, lent):
        f = apercu_cles.fiche(k)
        if apercu_cles.doute(k) or k not in noms:
            return None
        if k not in dehors:
            q = _fichier(X[k])
            dehors[k] = None if q is None else (q, _emballe(X[k]))
        if dehors[k] is None:
            return None
        return noms[k], f.dure, [noms.get(q) or autres.get(q, q and "?") for q in f.liens], dehors[k], f.entier if lent else 0

    return {f: k.hex() for f, k in apercu_cles.calcule(scene, vl, a, b, _monde() + vue, mot, lambda k: noms.get(k, ("", str(k)))).items()}
