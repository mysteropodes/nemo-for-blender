"""« Régler le son… » : l'égaliseur, les « s » adoucis, le compresseur et la réverbération, avec des points de départ tout faits. Le calcul et la pose sont ceux de son_net_ui.py"""
import bpy
from bpy.props import EnumProperty, IntProperty
from . import son_propre, son_regle
from .son_net_ui import Travail, choisis

LIEUX = [("PIECE", "Pièce", "Une chambre, un bureau : une demi-seconde"), ("SALLE", "Salle", "Un théâtre : une seconde et demie"), ("NEF", "Cathédrale", "Presque quatre secondes")]
DEPARTS = {"ZERO": ("Rien", (0, 0, 0, 0, 0, 0, 0, 0)), "CLAIR": ("Voix claire", (-2, -3, 3, 2, 40, 35, 0, 0)), "RADIO": ("Voix de radio", (4, -2, 3, 1, 50, 70, 0, 0)),
           "TELEPHONE": ("Téléphone", (-24, -9, 10, -24, 0, 60, 0, 0)), "SCENE": ("Sur une scène", (0, 0, 1, 0, 20, 20, 25, 1)), "LOIN": ("Au loin", (-8, 0, 0, -10, 0, 20, 90, 2))}


def remplit(q, r):
    """Met ces réglages dans la fenêtre. Une fonction à part : pendant un changement, Blender passe la fenêtre sans ses méthodes"""
    for k, v in zip(son_regle.CLES[:7], r):
        setattr(q, k, int(v))
    q.lieu = son_regle.ORDRE[int(r[7])]


def _depart(self, context):
    """Un point de départ remplit les réglages ; on les change ensuite comme on veut"""
    remplit(self, DEPARTS[self.depart][1])


def bande(nom, dit):
    return IntProperty(name=nom, description=dit, default=0, min=-24, max=24, soft_min=-12, soft_max=12)


def part(nom, dit):
    return IntProperty(name=nom, description=dit, default=0, min=0, max=100, subtype="PERCENTAGE")


class AK_OT_son_regle(Travail, bpy.types.Operator):
    "Donner un timbre à un son : égaliseur, « s » adoucis, compresseur, réverbération. Le son d'origine n'est pas touché : on peut revenir en arrière"
    bl_idname = "nemo_kit.son_regle"
    bl_label = "Régler le son"
    bl_options = {"REGISTER"}                           # c'est AK_OT_son_net_pose qui change la compo, et qui s'annule

    depart: EnumProperty(name="Style", description="Remplit les réglages ; on les change ensuite comme on veut", items=[(k, n, "") for k, (n, _r) in DEPARTS.items()], update=_depart, options={"SKIP_SAVE"})
    graves: bande("Graves", "Le poids d'une voix, la basse d'une musique : sous 120 Hz, en décibels")
    bas: bande("Bas-médiums", "La chaleur ; en baisser un peu enlève l'effet de boîte : autour de 400 Hz, en décibels")
    presence: bande("Présence", "Ce qui fait comprendre les mots : autour de 3 000 Hz, en décibels")
    aigus: bande("Aigus", "L'air et la brillance : au-dessus de 8 000 Hz, en décibels")
    siffle: part("Adoucir les « s »", "Baisse les s, ch et f qui sifflent, sans toucher au reste")
    compresse: part("Compresseur", "Retient ce qui est fort : la voix reste devant, plus égale et plus dense")
    reverbe: part("Réverbération", "Le lieu où l'on parle. Un calque qui finit avec son son s'allonge pour la laisser s'éteindre")
    lieu: EnumProperty(name="Lieu", description="La taille du lieu", items=LIEUX)

    def demande(self, o):
        r = *(getattr(self, k) for k in son_regle.CLES[:7]), son_regle.ORDRE.index(self.lieu)
        return son_propre.lus(o)[0], None if son_regle.vide(r) else r

    def invoke(self, context, event):
        r = DEPARTS[self.depart][1] if self.depart != "ZERO" else next(filter(None, (son_propre.lus(o)[1] for o in choisis(context))), None)
        if r:
            remplit(self, r)
        return self.ouvre(context, "Régler")

    def execute(self, context):
        if not getattr(self, "fenetre", False) and self.depart != "ZERO":      # appelé par un script, avec un style pour tout réglage
            remplit(self, DEPARTS[self.depart][1])
        return super().execute(context)

    def draw(self, context):
        c = self.layout.column()
        c.prop(self, "depart")
        c.separator()
        q = c.column(align=True)
        for k in ("graves", "bas", "presence", "aigus"):
            q.prop(self, k, slider=True)
        c.separator()
        q = c.column(align=True)
        for k in ("siffle", "compresse", "reverbe"):
            q.prop(self, k, slider=True)
        q = c.row()
        q.enabled = self.reverbe > 0
        q.prop(self, "lieu", expand=True)
        c.separator()
        c.prop(self, "ecoute", toggle=True, icon="PLAY")


FIND = [("Régler le son…", "Equalizer, EQ, parametric EQ, bass & treble, égaliseur, graves, aigus, compressor, compresseur, de-esser, sifflantes, reverb, écho, réverbération, téléphone, radio, high-low pass", "nemo_kit.son_regle", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_son_regle)


def unregister():
    bpy.utils.unregister_class(AK_OT_son_regle)
