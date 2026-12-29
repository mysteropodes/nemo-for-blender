"""« Corriger plusieurs dessins » : on choisit des cases, on corrige un seul dessin avec ses outils habituels, puis un clic reporte la correction sur les autres"""
import bpy
from bpy.props import BoolProperty, EnumProperty
from . import anim2d, cases, correction, liens, pelure
from .reperes import T, in_comp

_avant = {}                                             # par calque : le dessin corrigé, ceux qui recevront la correction, et ce qu'il y avait avant


def cles(o):
    return sorted(pelure.real(anim2d.keys(o)))


def dessin(lay, f):
    return next((q.drawing for q in lay.frames if q.frame_number == f), None)


def en_cours(o):
    """La correction ouverte sur ce calque. Les repères sont dans le dessin : annuler et rétablir la ferment et la rouvrent aussi"""
    e = _avant.get(o.name) if anim2d.drawn(o) else None
    return e if e and any(correction.marque_vu(dessin(lay, e["f"])) for lay in o.data.layers) else None


def vises(o, k, a, b):
    """Les autres dessins clés que montrent ces images ; aucun : tous ceux du calque. Un dessin lié ne compte qu'une fois"""
    L, W = cles(o), liens.who(o)
    got = {anim2d.holder(L, f) for f in range(a, b + 1)} - {k, None} or set(L) - {k}
    seen, out = {W.get(k)}, []
    for f in sorted(got):
        if W.get(f) not in seen:
            seen.add(W.get(f))
            out.append(f)
    return out


def forces(k, L, fondu):
    """De quelle part chaque dessin reçoit la correction : toute, ou de moins en moins en s'éloignant"""
    out = {}
    for way in ([f for f in L if f > k], [f for f in reversed(L) if f < k]):
        for i, f in enumerate(way):
            out[f] = 1 - (i + 1) / (len(way) + 1) if fondu else 1.0
    return out


def efface(o):
    for lay in o.data.layers:
        for f in liens.once(lay.frames):
            if f.drawing:
                correction.demarque(f.drawing)


class AK_OT_correction(bpy.types.Operator):
    bl_idname, bl_label, bl_options = "nemo_kit.correction", "Corriger plusieurs dessins", {"REGISTER", "UNDO"}
    do: EnumProperty(items=[(k, k, "") for k in ("START", "APPLY", "STOP")], options={"HIDDEN", "SKIP_SAVE"})
    fondu: BoolProperty(name="De moins en moins loin", description="Les dessins proches reçoivent presque toute la correction, les plus éloignés presque rien. Un trait ajouté ou gommé l'est partout")

    @classmethod
    def description(cls, context, p):
        return {"START": "Corrige ce dessin comme d'habitude (gomme, points, sculpture, couleur, traits en plus), puis reporte tout d'un clic sur les cases choisies. Sans cases choisies : sur tout le calque",
                "APPLY": "Ce qui a changé sur ce dessin passe aux traits qui lui répondent dans les autres. Chacun garde sa pose", "STOP": "Garder la correction sur ce dessin seulement"}[p.do]

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.scene.ak_2d and anim2d.drawn(context.object)

    def draw(self, context):
        if self.do == "APPLY":
            self.layout.prop(self, "fondu")

    def execute(self, context):
        o = context.object
        if o.hide_select:
            return self.dit("Ce calque est verrouillé")
        n = {"START": self.ouvre, "APPLY": self.reporte, "STOP": self.ferme}[self.do](context, o)
        if n == {"FINISHED"}:
            anim2d.touch(o)
            T().redraw()
        return n

    def dit(self, s):
        self.report({"WARNING"}, s)
        return {"CANCELLED"}

    def ouvre(self, context, o):
        ks = anim2d.keys(o)
        k = anim2d.holder(ks, context.scene.frame_current)
        if k is None or ks[k] != "FULL":
            return self.dit("Choisis un dessin clé : un intervalle se recalcule tout seul")
        L = vises(o, k, *cases.range_of(context))
        if not L:
            return self.dit("Ce calque n'a pas d'autre dessin clé")
        efface(o)
        D = [dessin(lay, k) for lay in o.data.layers]
        _avant[o.name] = {"f": k, "vers": L, "dr": [correction.copie(dr) if dr else None for dr in D]}
        for dr in filter(None, D):
            correction.marque(dr)
        if context.scene.frame_current != k:            # dessiner sur une image tenue ouvrirait un autre dessin
            context.scene.frame_set(k)
        self.report({"INFO"}, "Corrige ce dessin, puis reporte la correction depuis la barre au-dessus des cases")
        return {"FINISHED"}

    def reporte(self, context, o):
        e = en_cours(o)
        if e is None:
            return self.dit("Aucune correction en cours")
        F, faits, seuls, change = forces(e["f"], [f for f in e["vers"] if f in cles(o)], self.fondu), set(), 0, False
        for lay, avant in zip(o.data.layers, e["dr"]):
            dr = dessin(lay, e["f"])
            if avant is None or not correction.marque_vu(dr):
                continue
            C, neufs = correction.compare(avant[1], correction.lit(dr))
            change = change or bool(C or neufs)
            L = [f for f in F if dessin(lay, f) is not None] if C or neufs else []
            for f, face in zip(L, correction.pairees([dessin(lay, f) for f in L], avant)):
                n, lost = correction.reporte(dessin(lay, f), avant, C, neufs, F[f], face)
                faits |= {f} if n else set()
                seuls += lost
        if not change:
            return self.dit("Rien n'a encore changé sur ce dessin")
        efface(o)
        for f in faits:
            correction.aplats(context, o, f)
        self.report({"INFO"}, f"Correction reportée sur {len(faits)} dessins" + (f". {seuls} traits n'ont pas trouvé leur pendant" if seuls else ""))
        return {"FINISHED"}

    def ferme(self, context, o):
        _avant.pop(o.name, None)
        efface(o)
        return {"FINISHED"}


def barre(l, context):
    """Dans la barre au-dessus des cases : ouvrir une correction quand plusieurs dessins sont choisis, la reporter quand elle est faite"""
    o = context.object
    if not anim2d.drawn(o):
        return
    e = en_cours(o)
    if e:
        r = l.row(align=True)
        r.operator("nemo_kit.correction", text=bpy.app.translations.pgettext_iface("Reporter sur {0} dessins").format(len(e["vers"])), icon="CHECKMARK", depress=True, translate=False).do = "APPLY"
        r.operator("nemo_kit.correction", text="", icon="X").do = "STOP"
    elif cases.span and o.name in cases.span[0] and sum(cases.span[1] <= k <= cases.span[2] for k in cles(o)) > 1:
        l.operator("nemo_kit.correction", text="Corriger ensemble", icon="MOD_ARRAY").do = "START"


FIND = [("Corriger plusieurs dessins", "Edit multiple frames, multi-frame, reporter une correction, propager, corriger ensemble, gommer partout", "nemo_kit.correction", {"do": "START"}, 0)]


def register():
    bpy.utils.register_class(AK_OT_correction)


def unregister():
    _avant.clear()
    bpy.utils.unregister_class(AK_OT_correction)
