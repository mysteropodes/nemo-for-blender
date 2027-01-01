"""Documents d'Illustrator, de Photoshop et SVG : en métrage (une image) ou en composition (tous leurs calques), comme à l'importation dans After."""
import os
import bpy
from . import hors_saisie, legeres
from .formats import LAYERED, OLD
from .pixels import relit
from .shapes2d import tidy

SHARP = 2.0                                             # une image de vecteurs est dessinée deux fois plus grande que sa taille


def ext(path):
    return os.path.splitext(path)[1].lower()


def notes(d):
    """Ce qui n'a pas pu être repris → une phrase"""
    L = [f"{k} : {n}" if n > 1 else k for k, n in d.items()]
    return "À savoir : " + " ; ".join(L[:8]) + (f" ; et {len(L) - 8} autres remarques dans la console" if len(L) > 8 else "") if L else ""


def store(path):
    from .pixels import Store
    return Store(path)


def read(path, st, page=0):
    e = ext(path)
    if e in OLD:
        raise ValueError("Les fichiers .eps ne se lisent pas ici : l'ouvrir dans son logiciel de dessin et l'enregistrer en .ai ou en .svg")
    if e == ".svg":
        from . import import_svg
        d = import_svg.read(path, st)
    elif e in LAYERED:
        from . import import_psd
        d = import_psd.read(path, st)
    else:
        from . import import_ai
        d = import_ai.read(path, st, page)
    if not d.root.kids:
        raise ValueError(f"Rien à importer dans {os.path.basename(path)} : le document est vide")
    return d


def picture(context, path, page=0):
    """Tout le document dans une seule image → (chemin du PNG, échelle, remarques, dossier à garder)"""
    st = store(path)
    if ext(path) in LAYERED:
        from . import import_psd
        p, _size, said = import_psd.flat(path, st)
        return p, 1.0, said, st
    from . import build2d
    d = read(path, st, page)
    p = st.file(d.name)
    k = min(SHARP, 8192 / max(d.w, d.h, 1))
    tidy(d)
    build2d.soft(context, d, st, True)
    build2d.rasterize(context, d, p, k)
    return p, k, d.notes, st


def footage(context, path, page=0):
    """Importé en « Métrage » : un seul calque → (calque, remarques)"""
    from .footage import add_image
    p, k, said, st = picture(context, path, page)
    o = add_image(context, p)
    o.name = os.path.splitext(os.path.basename(path))[0]
    if k != 1:
        o.scale = (1 / k, 1 / k, 1)
    mark(o, path, k, page)
    st.keep(images(o))
    return o, said


def images(o):
    return [n.image for s in o.material_slots if s.material for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]


def mark(o, path, k, page):
    o["ak_source"], o["ak_echelle"], o["ak_page"], o["ak_date"] = path, k, page, os.path.getmtime(path)


def comp(context, path, new=False, page=0):
    """Importé en « Composition » : un dossier par calque du document, dans la compo ouverte ou dans une nouvelle → (dossier, remarques)"""
    st = store(path)
    d = read(path, st, page)
    c = place(context, d, st, new)
    c["ak_source"] = path
    return c, d.notes


def place(context, d, st, new=False):
    """Un document déjà lu, dans la compo ouverte ou dans une nouvelle à sa taille → son dossier"""
    from . import build2d
    from .comp import setup
    if not context.scene.get("ak_compo"):
        new = True
    if not new:
        c = build2d.build(context, d, st)
    else:
        old, s = context.scene, bpy.data.scenes.new(d.name)
        r = old.render
        w, h = max(4, round(d.w)), max(4, round(d.h))
        fps, long = (r.fps / r.fps_base, (old.frame_end + 1 - old.frame_start) * r.fps_base / r.fps) if old.get("ak_compo") else (25, 10)
        setup(s, min(w, 16384), min(h, 16384), fps, long, (1, 1, 1), "2D")
        if hasattr(s, "ak_timeline"):
            s.ak_timeline = True
        if context.window:
            context.window.scene = s
        with context.temp_override(scene=s, view_layer=s.view_layers[0], collection=s.collection):
            c = build2d.build(bpy.context, d, st)
    return c


def rescale(o, k):
    """Garde sa taille à un calque dont l'image a changé d'échelle, clés comprises"""
    if abs(k - 1) < 1e-6:
        return
    o.scale = [v * k for v in o.scale[:2]] + [o.scale[2]]
    from .reperes import T
    t = T()
    for fc in t.curves_for(o, "scale") if t else ():
        if fc.array_index < 2:
            for p in fc.keyframe_points:
                p.co.y, p.handle_left.y, p.handle_right.y = p.co.y * k, p.handle_left.y * k, p.handle_right.y * k


def swap(context, o, path, page=0):
    """Remplace le média d'un calque par ce document, en une image → (erreur ou « », remarques)"""
    from . import footage as F
    p, k, said, st = picture(context, path, page)
    old = o.get("ak_echelle", 1.0)
    bad = F.swap(o, p, context.scene)
    if bad:
        return bad, {}
    rescale(o, old / k)
    mark(o, path, k, page)
    st.keep(images(o))
    return "", said


def forget(o):
    """Le calque reçoit une image ordinaire : ce n'est plus un document"""
    rescale(o, o.get("ak_echelle", 1.0))
    for k in ("ak_source", "ak_echelle", "ak_page", "ak_date"):
        if k in o:
            del o[k]


@hors_saisie.finit()
class AK_OT_reload(bpy.types.Operator):
    "Relire les fichiers des calques sélectionnés : images, vidéos et documents modifiés entre-temps"
    bl_idname = "nemo_kit.reload"
    bl_label = "Recharger le métrage"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return hors_saisie.libre(context) and bool(context.selected_objects)

    def execute(self, context):
        n, kept = 0, 0
        for o in list(context.selected_objects):
            p = o.get("ak_source")
            try:
                if p:
                    if not os.path.isfile(p):
                        self.report({"WARNING"}, f"Fichier introuvable : {os.path.basename(p)}")
                    elif os.path.getmtime(p) == o.get("ak_date"):
                        kept += 1
                    else:
                        bad, _said = swap(context, o, p, o.get("ak_page", 0))
                        n += not bad
                        if bad:
                            self.report({"WARNING"}, bad)
                    continue
                for i in images(o):
                    if i.source in {"FILE", "MOVIE", "SEQUENCE"} and i.filepath and os.path.isfile(bpy.path.abspath(legeres.chemin(i))):
                        relit(i)
                        n += 1
            except (ValueError, RuntimeError, OSError) as e:
                self.report({"WARNING"}, str(e))
        if n:
            self.report({"INFO"}, f"{n} média{'s' * (n > 1)} rechargé{'s' * (n > 1)}")
        elif kept:
            self.report({"INFO"}, "Le fichier n'a pas changé")
        return {"FINISHED"} if n else {"CANCELLED"}


def register():
    bpy.utils.register_class(AK_OT_reload)


def unregister():
    bpy.utils.unregister_class(AK_OT_reload)
