"""Importer images, vidéos, séquences et sons comme des calques (fichier ou glisser-déposer)."""
import os
import bpy
from . import convert, formats, legeres, media_noeuds, sound
from .aplats import flat_material
from .comp import PX
from .empile import add_layer
from .fx_audio import KINDS
from .layers import plane_mesh

IMG = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".exr", ".webp", ".tga", ".bmp", ".hdr", ".dpx", ".cin", ".jp2", ".j2c") + convert.STILL
MOV = (".mov", ".mp4", ".m4v", ".webm", ".mkv", ".avi", ".gif", ".mxf", ".mpg", ".mpeg", ".m2v", ".ts", ".mts", ".m2ts", ".wmv", ".flv", ".ogv", ".dv", ".vob") + convert.FILM
SND = (".wav", ".mp3", ".aif", ".aiff", ".flac", ".ogg", ".m4a", ".aac", ".opus", ".wma", ".ac3", ".caf", ".mp2", ".oga")
ALL = IMG + MOV + SND + formats.DOCS + formats.TIMED + formats.PLAYED


def image_material(name, img):
    """Matière plate qui montre une image et sa transparence → (matière, nœud de l'image)"""
    m = flat_material(name)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image, t.extension, t.location = img, "CLIP", (-700, 200)
    nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    media_noeuds.pose(nt, t, img)
    return m, t


def logarithmic(path):
    """Un DPX dont les valeurs suivent la pellicule : Blender le convertit lui-même"""
    with open(path, "rb") as f:
        f.seek(801)
        return f.read(1) == b"\3"


def load(path, sequence=False):
    """Ouvre une image ou une vidéo, convertie si Blender ne sait pas la lire → (image, chemin lu)"""
    base, ext = os.path.basename(path), os.path.splitext(path)[1].lower()
    if not os.path.isfile(path):
        raise RuntimeError(f"Fichier introuvable : {base}")
    if convert.needed(path):
        if sequence:
            raise RuntimeError(f"Une séquence {ext} ne se lit pas ici : l'exporter en PNG")
        path = convert.convert(path)
    for again in (False, True):
        img = None if sequence else next((i for i in bpy.data.images if i.source == "FILE" and not i.library and os.path.normpath(bpy.path.abspath(i.filepath)) == os.path.normpath(path)), None)
        img = img or bpy.data.images.load(path, check_existing=False)       # deux vidéos lues à deux moments : deux images ; une suite et sa première image aussi
        if img.size[0] and img.size[1]:
            if path.lower().endswith(".dpx") and not logarithmic(path):
                img.colorspace_settings.name = "sRGB"   # Blender le croit linéaire : trop clair
            if img.source == "FILE" and img.packed_file is None and path.startswith(bpy.app.tempdir):
                img.pack()                              # convertie, dans un projet pas encore enregistré
            if not sequence:
                media_noeuds.comme(img)
            return img, path
        if not img.users:
            bpy.data.images.remove(img)
        if again or sequence or path.endswith(".png"):
            break
        path = convert.convert(path, ext in MOV)        # abîmé, ou codec inconnu de Blender : ffmpeg essaie
    raise RuntimeError(f"Image illisible : {base}")


def keep(path, sequence=False):
    """Ouvre un média pour le projet seul, sans calque : il y reste même si rien ne s'en sert encore"""
    if path.lower().endswith(SND):
        x = bpy.data.sounds.load(path, check_existing=True)
    else:
        x, path = load(path, sequence)
        if sequence:
            x.source = "SEQUENCE"
    x.use_fake_user = True
    return x


def numbers(path):
    """Les numéros des images de cette suite, dans l'ordre"""
    base, ext = os.path.splitext(os.path.basename(path))
    base, ext = base.rstrip("0123456789"), ext.lower()
    return sorted(int(f[len(base):-len(ext)]) for f in os.listdir(os.path.dirname(path))
                  if f.startswith(base) and f.lower().endswith(ext) and f[len(base):-len(ext)].isdigit())


def add_image(context, path, sequence=False):
    name = os.path.splitext(os.path.basename(path))[0]
    sequence = sequence and name[-1:] in "0123456789"   # sans numéro, ce n'est qu'une image
    img, path = load(path, sequence)
    w, h = img.size
    m, t = image_material(name, img)
    if sequence:
        img.source = "SEQUENCE"
        nums = numbers(path)
        t.image_user.frame_duration = nums[-1] - nums[0] + 1
        t.image_user.frame_offset = nums[0] - 1
    elif img.source == "MOVIE":
        t.image_user.frame_duration = max(1, img.frame_duration)
    if img.source in {"MOVIE", "SEQUENCE"}:
        t.image_user.frame_start = context.scene.frame_current
        t.image_user.use_auto_refresh = True
    o = add_layer(context, bpy.data.objects.new(name, plane_mesh(name, w / PX, h / PX)), m)
    if img.source in {"MOVIE", "SEQUENCE"}:
        from . import remap, video_branche
        video_branche.bind(o, context.scene)
        remap.fit(o, context.scene)
        if img.source == "MOVIE" and context.scene.get("ak_compo") and sound.readable(bpy.path.abspath(path)):       # une vidéo vient avec son son
            sound.give(o, path, context.scene.frame_current)
            sound.settle(context.scene)
            context.scene.sync_mode = "FRAME_DROP"
    return o


def swap(o, path, scene):
    """Change le média d'un calque : il garde sa place, ses clés, ses effets et ses caches"""
    from . import fx, temps_video, video_branche
    from .fx_noeuds import image_node
    ext, stem = os.path.splitext(path)[1].lower(), os.path.splitext(os.path.basename(path))[0]
    old = o.get("ak_son") or ""
    if sound.pure(o):
        if ext not in SND + MOV or not sound.readable(path):
            return "Ce fichier ne contient pas de son"
        o["ak_son"] = path
        for k in {"ak_brut", "ak_net", "ak_regle"} & set(o.keys()):       # le nettoyage de l'ancien (son_propre.py) ne le concerne pas
            del o[k]
        refresh(o)
    else:
        src = temps_video.source(o) or o
        n = image_node(src)
        if n is None or n.image is None:
            return "Ce calque n'a pas de média à remplacer"
        if ext not in IMG + MOV:
            return "Choisir une image ou une vidéo"
        try:
            img, path = load(path)
        except RuntimeError as e:
            return str(e)
        (w, h), (w0, h0), old = img.size, legeres.taille(n.image), legeres.chemin(n.image)
        start = src.get("ak_start", src.ak_entree if src.ak_duree else scene.frame_start)
        for s in src.material_slots:                    # la matière d'une copie n'est pas touchée
            if s.material and s.material.node_tree == n.id_data and s.material.users > 1:
                s.material = s.material.copy()
        n = image_node(src)
        n.image_user.driver_remove("frame_offset")
        n.image = img
        media_noeuds.pose(n.id_data, n, img)
        for k in ("ak_start", "ak_first", "ak_n", "ak_fps", temps_video.TOURS, temps_video.DU_FICHIER, "ak_stretch", "ak_remap", "ak_son", "ak_sid", "ak_brut", "ak_net", "ak_regle", *temps_video.RALENTI, "ak_flou_film"):
            if k in src:
                del src[k]
        if src.type == "MESH" and w0 and h0 and (w, h) != (w0, h0):
            if src.data.users > 1:
                src.data = src.data.copy()
            for v in src.data.vertices:
                v.co.x, v.co.y = v.co.x * w / w0, v.co.y * h / h0
            src.data.update()
        if img.source == "MOVIE":
            u = n.image_user
            u.frame_start, u.frame_duration, u.frame_offset, u.use_auto_refresh = round(start), max(1, img.frame_duration), 0, True
            video_branche.bind(src, scene)
            if sound.readable(path):
                sound.give(src, path, start)
        for x in {src, o}:
            if x.get("ak_fx") or x.get("ak_fxs"):
                fx.rebuild(x)
    if o.name.split(".")[0] == os.path.splitext(os.path.basename(old))[0]:
        o.name = stem
    sound.settle(scene)
    return ""


def add_sound(context, path):
    s = context.scene
    if s.get("ak_compo"):
        if not sound.readable(path):
            raise RuntimeError(f"Son illisible : {os.path.basename(path)}")
        return sound.new(context, path)
    se = s.sequence_editor or s.sequence_editor_create()
    used = {x.channel for x in se.strips}
    se.strips.new_sound(os.path.basename(path), path, next(c for c in range(1, 129) if c not in used), s.frame_current)
    s.sync_mode = "FRAME_DROP"          # la lecture suit le son


def refresh(x):
    """Le son de ce calque a changé de fichier, ou de temps"""
    from . import fx, fx_pile
    for o in bpy.data.objects:
        if any(k in KINDS and o.get(fx_pile.prop(i, "carte")) == x for i, k, _on in fx_pile.stack(o)):
            fx.rebuild(o)
