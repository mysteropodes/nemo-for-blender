"""Table de couleurs (.cube) : l'étalonnage d'un film, posé sur un calque ou sur toute la compo.
La table devient une petite image rangée dans le projet : le rendu la lit sans le fichier d'origine, et sans Nemo Kit."""
import hashlib
import os
import bpy
from bpy.props import IntProperty, StringProperty
from . import fx
from .fx_plus import N

MOST = 129                                              # côté d'une table, au plus


def read(path):
    """→ (sorte 1 ou 3, côté, plus petite entrée, plus grande entrée, valeurs)"""
    size, kind, lo, hi, out = 0, 3, (0.0, 0.0, 0.0), (1.0, 1.0, 1.0), []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            w = line.split("#")[0].split()
            if not w:
                continue
            k = w[0].upper()
            if k in {"LUT_3D_SIZE", "LUT_1D_SIZE"}:
                size, kind = int(w[1]), int(k[4])
            elif k in {"DOMAIN_MIN", "DOMAIN_MAX"}:
                v = tuple(float(x) for x in w[1:4])
                lo, hi = (v, hi) if k.endswith("MIN") else (lo, v)
            elif k in {"LUT_3D_INPUT_RANGE", "LUT_1D_INPUT_RANGE"}:
                lo, hi = (float(w[1]),) * 3, (float(w[2]),) * 3
            elif len(w) == 3:
                try:
                    out.append(tuple(float(x) for x in w))
                except ValueError:
                    pass
    if size < 2 or kind == 3 and size > MOST or len(out) != size ** (3 if kind == 3 else 1) or any(b - a < 1e-6 for a, b in zip(lo, hi)):
        raise ValueError
    return kind, size, lo, hi, out


def picture(path):
    """L'image de cette table : une tranche de bleu à côté de l'autre. La même table ne se range qu'une fois"""
    import numpy as np
    kind, n, lo, hi, v = read(path)
    a = np.ones((len(v), 4), np.float32)
    a[:, :3] = v
    mark = hashlib.md5(a.tobytes() + repr((kind, n, lo, hi)).encode()).hexdigest()
    old = next((i for i in bpy.data.images if i.get("ak_lut") == mark), None)
    if old:
        return old
    w, h = (n * n, n) if kind == 3 else (min(n, 4096), -(-n // 4096))
    if kind == 3:
        a = a.reshape(n, n, n, 4).transpose(1, 0, 2, 3).reshape(h, w, 4)      # le rouge change le plus vite, puis le vert, puis le bleu
    else:
        a = a[np.round(np.linspace(0, n - 1, w)).astype(int)].reshape(1, w, 4)
        h = 1
    i = bpy.data.images.new("LUT · " + os.path.splitext(os.path.basename(path))[0], w, h, alpha=False, float_buffer=True, is_data=True)
    i.pixels.foreach_set(a.ravel())
    i.update()
    i.pack()
    i["ak_lut"], i["ak_genre"], i["ak_cote"], i["ak_min"], i["ak_max"] = mark, kind, n if kind == 3 else w, lo, hi
    return i


def give(o, i, path):
    """Choisit la table de l'effet. Rend pourquoi elle ne va pas, ou rien : l'ancienne reste alors en place"""
    p = bpy.path.abspath(path.strip())
    if not path.strip():
        o.pop(fx.prop(i, "table"), None)
        o[fx.prop(i, "fichier")] = ""
        return None
    if not os.path.isfile(p):
        return "Ce fichier n'existe pas"
    try:
        o[fx.prop(i, "table")] = picture(p)
    except (ValueError, IndexError, OSError):
        return "Ce fichier n'est pas une table .cube lisible"
    o[fx.prop(i, "fichier")] = path.strip()
    return None


def table(o, i):
    t = o.get(fx.prop(i, "table"))
    return t if isinstance(t, bpy.types.Image) and "ak_lut" in t else None


def coded(x):
    """Lumière → valeur d'écran : c'est ce qu'une table attend"""
    y = x.least(0)
    low = y.under(.0031308)
    return low * y * 12.92 + (1 - low) * (y.least(.0031308) ** (1 / 2.4) * 1.055 - .055)


def light(x):
    y = x.least(0)
    low = y.under(.04045)
    return low * y / 12.92 + (1 - low) * ((y.least(.04045) + .055) / 1.055) ** 2.4


def look(net, img, src, split, whole, read):
    """src passé dans la table. split et whole : séparer et combiner une couleur ; read(colonne, ligne) → la case, comptée depuis 0"""
    n, lo, hi = int(img["ak_cote"]), img["ak_min"], img["ak_max"]
    c = [((coded(N(net, x)) - a) / (b - a)).least(0).most(1) * (n - 1) for x, a, b in zip(split(src), lo, hi)]
    low = [x.floor().most(n - 2) for x in c]
    part = [x - z for x, z in zip(c, low)]
    get = lambda x, y: [N(net, v) for v in split(read(x, y))]
    if img["ak_genre"] == 1:
        out = [get(z, 0)[k] * (1 - t) + get(z + 1, 0)[k] * t for k, (z, t) in enumerate(zip(low, part))]
    else:                                               # les huit cases autour de la couleur
        out = [N(net, 0.0)] * 3
        for r in (0, 1):
            for v in (0, 1):
                for b in (0, 1):
                    w = 1
                    for on, t in zip((r, v, b), part):
                        w = (t if on else 1 - t) * w
                    out = [q + w * p for q, p in zip(out, get(low[0] + r + (low[2] + b) * n, low[1] + v))]
    return whole([light(x).v for x in out])


def spot(net, img, x, y, z=0.0):
    w, h = img.size
    return net.xyz(((x + .5) / w).v, ((y + .5) / h).v if isinstance(y, N) else (y + .5) / h, z)


def shader(net, img, src):
    def read(x, y):                                     # « Closest » : sinon la carte graphique lit une version réduite de la table là où la couleur change vite
        n = net("ShaderNodeTexImage", {0: spot(net, img, x, y)}, image=img, interpolation="Closest", extension="EXTEND")
        n.name = "AK_fx_cache"
        return n.outputs[0]
    return look(net, img, src, lambda c: net("ShaderNodeSeparateColor", {0: c}).outputs[:3], lambda c: net("ShaderNodeCombineColor", dict(enumerate(c))).outputs[0], read)


def comp(net, img, src):
    pic = net("CompositorNodeImage", image=img).outputs[0]

    def read(x, y):
        n = net("CompositorNodeMapUV", {"Image": pic, "UV": spot(net, img, x, y, 1.0)})
        n.inputs["Interpolation"].default_value = "Nearest"
        n.inputs["Extension X"].default_value = n.inputs["Extension Y"].default_value = "Extend"
        return n.outputs[0]
    a = net("CompositorNodeSeparateColor", {0: src}).outputs["Alpha"]
    return look(net, img, src, lambda c: net("CompositorNodeSeparateColor", {0: c}).outputs[:3], lambda c: net("CompositorNodeCombineColor", {**dict(enumerate(c)), 3: a}).outputs[0], read)


class AK_OT_lut(bpy.types.Operator):
    "Choisir une table de couleurs, un fichier .cube"
    bl_idname = "nemo_kit.lut"
    bl_label = "Choisir une table de couleurs"
    bl_options = {"REGISTER", "UNDO"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*.cube", options={"HIDDEN"})
    i: IntProperty(options={"HIDDEN"})
    clear: bpy.props.BoolProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.mode == "OBJECT"

    def invoke(self, context, event):
        if self.clear:
            return self.execute(context)
        self.filepath = context.object.get(fx.prop(self.i, "fichier"), "")
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        o = context.object
        q = next((q for n, k, _on in fx.stack(o) if n == self.i and k == "lut" for q in fx.FX[k][3] if q[0] == "fichier"), None)
        if q is None:
            return {"CANCELLED"}
        why = fx.set_param(o, self.i, q, "" if self.clear else self.filepath)
        if why:
            self.report({"WARNING"}, why)
            return {"CANCELLED"}
        return {"FINISHED"}


def ui(c, o, i):
    r = c.row(align=True)
    img = table(o, i)
    r.operator("nemo_kit.lut", text=img.name.removeprefix("LUT · ") if img else "Choisir un fichier .cube…", icon="COLOR", translate=False).i = i
    if img:
        b = r.operator("nemo_kit.lut", text="", icon="X")
        b.i, b.clear = i, True


def register():
    bpy.utils.register_class(AK_OT_lut)


def unregister():
    bpy.utils.unregister_class(AK_OT_lut)
