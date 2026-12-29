"""Exports prêts à l'emploi, dont ProRes 4444 avec transparence pour After."""
import os
import time
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from . import export_images, finesse, fx_echelle, machine, rendu_2d, son_fondu, sound

# Le numéro de chaque format est écrit dans les projets : ne jamais le changer
KINDS = [("MP4", "MP4 H.264", "Avec le fond de la compo", 0), ("H265", "MP4 H.265", "Avec le fond de la compo ; deux fois plus léger que le H.264, moins lu partout", 4),
         ("PRORES", "ProRes", "Pour le montage et le compositing ; fond transparent en 4444", 1), ("WEBM", "WebM VP9 + alpha", "Pour le web, avec transparence", 3),
         ("PNG", "Suite d'images", "Une image par fichier : PNG, EXR, TIFF ou JPEG", 2), ("SOUND", "Son seul", "WAV, MP3 ou AAC", 5)]
ENDS = {"MP4": ".mp4", "H265": ".mp4", "PRORES": ".mov", "WEBM": ".webm", "PNG": ""}
SOUNDS = {"WAV": (".wav", "WAV", "PCM"), "MP3": (".mp3", "MP3", "MP3"), "AAC": (".aac", "AAC", "AAC")}
SPANS = [("COMP", "Compo entière", ""), ("WORK", "Zone de travail", "")]


class Options:
    """Les choix communs à l'export direct et à la file de rendu"""
    profile: EnumProperty(name="ProRes", default="4444", items=[("422_PROXY", "ProRes 422 Proxy", "Le plus léger"), ("422_LT", "ProRes 422 LT", ""), ("422_STD", "ProRes 422", ""), ("422_HQ", "ProRes 422 HQ", ""),
                                                                ("4444", "ProRes 4444 + alpha", "Garde la transparence"), ("4444_XQ", "ProRes 4444 XQ + alpha", "Garde la transparence ; très lourd")])
    image: EnumProperty(name="Images", default="PNG8", items=export_images.CHOIX)
    quality: EnumProperty(name="Qualité", default="HIGH", items=[("PERC_LOSSLESS", "Presque sans perte", ""), ("HIGH", "Haute", ""), ("MEDIUM", "Moyenne", ""), ("LOW", "Basse", ""), ("RATE", "Débit au choix", "Débit moyen en mégabits par seconde")])
    rate: FloatProperty(name="Débit (Mbit/s)", default=10, min=.1, max=400, soft_max=100, precision=1, step=100)
    codec: EnumProperty(name="Son", default="WAV", items=[("WAV", "WAV 16 bits", "Sans perte"), ("MP3", "MP3", ""), ("AAC", "AAC", "")])
    kbits: IntProperty(name="Débit du son (kbit/s)", default=256, min=32, max=320)
    size: EnumProperty(name="Taille", default="100", items=[("100", "100 %", "Taille de la compo"), ("75", "75 %", ""), ("50", "50 %", ""), ("25", "25 %", ""), ("200", "200 %", ""), ("CUSTOM", "Largeur au choix", "La hauteur suit")])
    finesse: EnumProperty(name="Bords", default="AUTO", items=finesse.CHOIX)
    moteur: EnumProperty(name="Calcul", default="AUTO", items=rendu_2d.CHOIX)
    width: IntProperty(name="Largeur", default=1280, min=16, max=16384, subtype="PIXEL")


def pick(o, k):
    """Un choix, ou sa valeur d'origine"""
    return getattr(o, k, None) if o is not None and hasattr(o, k) else {"profile": "4444", "image": "PNG8", "quality": "HIGH", "rate": 10.0, "codec": "WAV", "kbits": 256, "size": "100", "width": 1280, "finesse": "AUTO", "moteur": "AUTO"}[k]


def ending(kind, opt=None):
    return SOUNDS[pick(opt, "codec")][0] if kind == "SOUND" else ENDS[kind]


def stem(path):
    """Le chemin sans son extension ; « film_v1.2 » garde son nom entier"""
    a, e = os.path.splitext(path)
    return a if e.lower() in {*ENDS.values(), ".mkv", *export_images.FINS, *(q[0] for q in SOUNDS.values())} else path


def clear(kind, opt=None):
    """Ce fichier garde-t-il la transparence ?"""
    return kind == "WEBM" or kind == "PNG" and export_images.transparent(pick(opt, "image")) or kind == "PRORES" and pick(opt, "profile").startswith("4444")


def target(s, opt=None):
    """Taille du fichier, en nombres pairs dès qu'elle change : les vidéos l'exigent"""
    w, h = s.render.resolution_x, s.render.resolution_y
    k = pick(opt, "size")
    if k == "100":
        return w, h
    z = pick(opt, "width") / w if k == "CUSTOM" else int(k) / 100
    return tuple(max(16, 2 * round(v * z / 2)) for v in (w, h))


def configure(scene, kind, path, opt=None):
    r = scene.render
    im, ff = r.image_settings, r.ffmpeg
    r.film_transparent = clear(kind, opt)
    if kind == "SOUND":
        return
    if kind == "PNG":
        export_images.regle(im, pick(opt, "image"))
        r.filepath = os.path.join(path, "") if os.path.isdir(path) else path + "_"
        return
    im.media_type = "VIDEO"
    im.file_format = "FFMPEG"
    if kind == "PRORES":
        ff.format, ff.codec, ff.ffmpeg_prores_profile = "QUICKTIME", "PRORES", pick(opt, "profile")
    else:
        ff.format, ff.codec = ("WEBM", "WEBM") if kind == "WEBM" else ("MPEG4", "H265" if kind == "H265" else "H264")
        q = pick(opt, "quality")
        ff.constant_rate_factor = "NONE" if q == "RATE" else q
        if q == "RATE":
            v = round(pick(opt, "rate") * 1000)
            ff.video_bitrate, ff.minrate, ff.maxrate, ff.buffersize = v, 0, round(v * 1.5), min(2000, max(224, round(v / 4)))
    im.color_mode = "RGBA" if r.film_transparent else "RGB"
    ff.audio_codec = {"PRORES": "PCM", "WEBM": "OPUS"}.get(kind, "AAC")
    if kind in {"H265", "WEBM"}:
        ff.audio_bitrate = 192
    r.use_file_extension = True
    r.filepath = path + ENDS[kind]                      # sans extension, Blender ajoute « 0001-0250 »


# ---------------------------------------------------------------- une autre taille que celle de la compo
def _trees(nt, seen):
    if nt and nt not in seen:
        seen.add(nt)
        yield nt
        for n in nt.nodes:
            if n.type == "GROUP":
                yield from _trees(n.node_tree, seen)


def shrink(s, opt):
    """Change la taille du rendu. Les expressions lisent toujours la taille de la compo, et les flous comptés en pixels suivent"""
    r = s.render
    w, h = target(s, opt)
    if pick(opt, "size") == "100":
        return
    k = w / r.resolution_x
    s["ak_taille"] = [r.resolution_x, r.resolution_y, r.resolution_percentage]
    r.resolution_percentage = 100
    for nt in list(_trees(s.compositing_node_group, set())):
        if fx_echelle.ZOOM in nt.nodes:                 # cet arbre mesure lui-même son échelle : compter la réduction ici l'appliquerait deux fois
            continue
        for n in list(nt.nodes):
            q = n.inputs.get("Size") if n.bl_idname == "CompositorNodeBlur" else n.inputs[1] if n.bl_idname == "CompositorNodePixelate" else None
            if q is None or not q.links:
                continue
            m = nt.nodes.new("ShaderNodeVectorMath" if q.type == "VECTOR" else "ShaderNodeMath")
            m.name = "AK taille"
            m.operation = "SCALE" if q.type == "VECTOR" else "MULTIPLY"
            (m.inputs["Scale"] if q.type == "VECTOR" else m.inputs[1]).default_value = k
            nt.links.new(q.links[0].from_socket, m.inputs[0])
            nt.links.new(m.outputs[0], q)
    r.resolution_x, r.resolution_y = w, h


def regrow(s):
    if "ak_taille" not in s:
        return
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = s["ak_taille"]
    del s["ak_taille"]
    for nt in list(_trees(s.compositing_node_group, set())):
        for m in [n for n in nt.nodes if n.name.startswith("AK taille")]:
            for l in list(m.outputs[0].links):
                nt.links.new(m.inputs[0].links[0].from_socket, l.to_socket)
            nt.nodes.remove(m)


# ---------------------------------------------------------------- le son seul
def audible(s):
    return any(q.type == "SOUND" and not q.mute for q in (s.sequence_editor.strips_all if s.sequence_editor else ()))


def mix(s, path, opt):
    """Écrit le son de la compo, de sa première à sa dernière image"""
    end, box, codec = SOUNDS[pick(opt, "codec")]
    q = dict(bitrate=pick(opt, "kbits")) if codec != "PCM" else dict(format="S16")
    part = path + ".part" + end                         # le vrai nom seulement une fois le son complet
    if os.path.exists(part):
        os.remove(part)
    with son_fondu.ecoute(s, sound.PATH):
        _ecrit(part, box, codec, q)
    if not os.path.exists(part) or not os.path.getsize(part):
        raise RuntimeError("le son n'a pas été écrit")
    os.replace(part, path + end)


def _ecrit(part, box, codec, q):
    bpy.ops.sound.mixdown(filepath=part, container=box, codec=codec, mixrate=48000, channels="STEREO", check_existing=False, relative_path=False, **q)
    if bpy.app.version < (5, 3, 0):                     # Blender 5.2 rend la main avant d'avoir écrit, et ne dit pas quand il a fini
        t, size, still = time.time(), 0, time.time()
        while time.time() - still < (1 if size else 4) and time.time() - t < 600:
            time.sleep(.05)
            n = os.path.getsize(part) if os.path.exists(part) else 0
            if n != size:
                size, still = n, time.time()


# ---------------------------------------------------------------- les choix, à l'écran
def draw(l, q, s, both=True):
    """both : le format et la durée aussi (la file les montre à sa façon)"""
    if both:
        l.prop(q, "kind")
        l.prop(q, "span")
    if q.kind == "PRORES":
        l.prop(q, "profile", text="Profil" if both else "")
    elif q.kind == "SOUND":
        l.prop(q, "codec", text="Son" if both else "")
        if q.codec != "WAV":
            l.prop(q, "kbits")
        if not audible(s):
            l.label(text="Aucun son dans cette compo", icon="INFO")
        return
    elif q.kind == "PNG":
        l.prop(q, "image", text="Images" if both else "")
    else:
        r = l.row(align=True) if not both else l
        r.prop(q, "quality", text="Qualité" if both else "")
        if q.quality == "RATE":
            r.prop(q, "rate", text="Débit (Mbit/s)" if both else "Mbit/s")
    r = l.row(align=True) if not both else l
    r.prop(q, "size", text="Taille" if both else "")
    if q.size == "CUSTOM":
        r.prop(q, "width", text="Largeur" if both else "")
    r.prop(q, "finesse", text="Bords" if both else "")
    r.prop(q, "moteur", text="Calcul" if both else "")
    w, h = target(s, q)
    if q.size != "100":
        l.label(text=f"{w} × {h} px")
    if q.kind != "PNG" and q.size == "100" and (w % 2 or h % 2):
        l.label(text="Taille impaire : la vidéo perdra un pixel", icon="INFO")


class AK_OT_export(Options, bpy.types.Operator):
    "Rendre la compo dans un fichier"
    bl_idname = "nemo_kit.export"
    bl_label = "Exporter"
    filepath: StringProperty(subtype="FILE_PATH")
    kind: EnumProperty(name="Format", items=KINDS)
    span: EnumProperty(name="Durée", items=SPANS)
    launch: BoolProperty(default=True, options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        base = os.path.dirname(bpy.data.filepath) or machine.desktop()
        self.filepath = os.path.join(base, bpy.path.clean_name(context.scene.name))
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def draw(self, context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        draw(l, self, context.scene)
        from . import renders
        for f in renders.VOLET[1:]:
            f(l)

    def execute(self, context):
        s, path = context.scene, stem(bpy.path.abspath(self.filepath))
        if not self.launch:
            configure(s, self.kind, path, self)
            return {"FINISHED"}
        from . import renders
        if renders.busy():
            self.report({"INFO"}, "Un rendu est déjà en cours")
            return {"CANCELLED"}
        if self.kind == "SOUND" and not audible(s):
            self.report({"INFO"}, "Aucun son dans cette compo")
            return {"CANCELLED"}
        pris = renders.pris()
        if self.kind == "PNG" and os.path.isdir(path) and any(os.path.splitext(f)[1].lower() in export_images.FINS for f in os.listdir(path)):
            path = wanted = os.path.join(path, bpy.path.clean_name(s.name))      # un dossier où il y a déjà des images : la suite prend le nom de la compo
            path = stem(renders.free(path, "PNG", pris, self))
        else:
            wanted, path = path, stem(renders.free(path, self.kind, pris, self)) if self.kind != "PNG" or not os.path.isdir(path) else path
        fond = renders.a_part() if self.kind != "SOUND" else None
        if not (fond.exporte(context, self, path) if fond else renders.once(context, self, path)):
            self.report({"WARNING"}, "Le rendu n'a pas pu se faire")
            return {"CANCELLED"}
        if path != wanted:
            self.report({"INFO"}, f"Ce fichier existait déjà : enregistré sous « {os.path.basename(path)}{ending(self.kind, self)} »")
        elif fond:
            self.report({"INFO"}, "Le rendu se fait en arrière-plan : tu peux continuer à travailler")
        elif self.kind == "SOUND":
            self.report({"INFO"}, f"Son enregistré : {os.path.basename(path)}{ending(self.kind, self)}")
        return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_export)


def unregister():
    bpy.utils.unregister_class(AK_OT_export)
