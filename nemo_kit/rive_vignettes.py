"""Les artboards d'un .riv en images : à l'import d'un fichier qui en a plusieurs, et d'un clic dans le volet. Un clic sur l'un d'eux, et le calque le joue"""
import os
import bpy
import bpy.utils.previews
from . import rangement, rive_calque, rive_moteur
from .rive_volet import nom

COTE, QUAND, PAR_LIGNE, MAX = 256, .5, 4, 24            # pixels du grand côté ; seconde montrée : au tout début, beaucoup de fichiers sont encore vides
_vues = [None]


def _dessine(f, B, rep):
    for b, x in enumerate(B[:MAX]):
        p = os.path.join(rep, f"{b}.png")
        if os.path.isfile(p):
            continue
        k = COTE / max(x["w"], x["h"], 1)
        try:
            f.joue(b, 0, 0, None, -2)
            f.avance(QUAND)
            f.dessine(max(1, round(x["w"] * k)), max(1, round(x["h"] * k)), p)
        except RuntimeError:                            # un artboard qui ne joue rien : il garde son nom, sans image
            pass


def images(path):
    """[(rang, nom, numéro de l'image ou 0)] : une par artboard, dessinées une fois par version du fichier"""
    B, m = rive_moteur.contenu(path), rive_moteur.marque(path)
    rep = rangement.dossier(os.path.join("rive_vues", m))
    if any(not os.path.isfile(os.path.join(rep, f"{b}.png")) for b in range(len(B[:MAX]))):
        rive_moteur.a_part(rive_moteur._lit, path, lambda f: _dessine(f, B, rep))
    out = []
    for b in range(len(B[:MAX])):
        p, k = os.path.join(rep, f"{b}.png"), f"{m}_{b}"
        if k not in _vues[0] and os.path.isfile(p):
            _vues[0].load(k, p, "IMAGE")
        out.append((b, nom(B, b, "Artboard"), _vues[0][k].icon_id if k in _vues[0] else 0))
    return out


class AK_OT_rive_planches(bpy.types.Operator):
    "Voir les artboards du fichier, et choisir celui que joue ce calque"
    bl_idname = "nemo_kit.rive_planches"
    bl_label = "Choisir un artboard"

    @classmethod
    def poll(cls, context):
        return context.object is not None and rive_calque.CLE in context.object and rive_moteur.lib() is not None

    def invoke(self, context, event):
        try:
            self.vues = images(rive_calque.fiche(context.object)["src"])
        except (RuntimeError, OSError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return context.window_manager.invoke_popup(self, width=150 * min(PAR_LIGNE, len(self.vues)) + 20)

    def draw(self, context):
        d = rive_calque.fiche(context.object) if context.object else None
        if d is None:
            return
        self.layout.label(text="Choisir un artboard")
        g = self.layout.grid_flow(row_major=True, columns=min(PAR_LIGNE, len(self.vues)), even_columns=True, even_rows=True)
        for b, n, image in self.vues:
            c = g.column(align=True)
            c.template_icon(icon_value=image, scale=6)
            q = c.operator("nemo_kit.rive_joue", text=n, depress=b == d["board"], translate=False)
            q.quoi, q.choix = "PLANCHE", str(b)

    def execute(self, context):
        return {"FINISHED"}


def propose(context, o):
    """Après l'import : plusieurs artboards, on les montre. Le premier est déjà posé, rien n'oblige à répondre"""
    if not bpy.app.background and len(rive_moteur.contenu(rive_calque.fiche(o)["src"])) > 1:
        bpy.ops.nemo_kit.rive_planches("INVOKE_DEFAULT")


def register():
    _vues[0] = bpy.utils.previews.new()
    bpy.utils.register_class(AK_OT_rive_planches)


def unregister():
    bpy.utils.unregister_class(AK_OT_rive_planches)
    bpy.utils.previews.remove(_vues[0])
    _vues[0] = None
