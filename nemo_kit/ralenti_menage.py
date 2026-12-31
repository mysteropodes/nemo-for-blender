"""« Supprimer les ralentis inutilisés » : chaque réglage d'un ralenti écrit une nouvelle suite d'images, et l'ancienne reste sur le disque.
Rien ne part tout seul : une annulation, une copie du projet ou un autre projet peut encore lire une suite. On montre la place prise, et on choisit."""
import os
import re
import bpy
from bpy.props import BoolProperty, CollectionProperty, FloatProperty, StringProperty
from . import projet_lu, rangement

NOM, IMAGE = re.compile(r".+ - (ralenti|images|feu)( \d+)?"), re.compile(r"r_\d{6}\.(jpg|png)|compo_\d{5}\.png|feu_\d{5}\.jpg")        # et les compos affichées sur un objet 3D (compo_objet.py), et les feux (fx_feu_pose.py)
VUS = 14                                                # lignes au plus dans la fenêtre


def _memes(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def poids(d):
    """Place prise par une suite, en octets, ou None si ce dossier contient autre chose que nos images : on n'y touche pas"""
    vus, n = set(), 0
    try:
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if not IMAGE.fullmatch(f) or os.path.islink(p) or not os.path.isfile(p):
                return None
            s = os.stat(p)
            if (s.st_dev, s.st_ino) not in vus or not s.st_ino:      # la même image sous plusieurs numéros ne prend sa place qu'une fois
                vus.add((s.st_dev, s.st_ino))
                n += s.st_size
    except OSError:
        return None
    return n or None


def inutiles():
    """[(dossier, octets, sûr)] : les suites que ce projet ne lit pas. sûr : à côté de ce projet, seul dans son dossier, et enregistré : sa version sur le disque peut encore lire ce que celle d'ici a quitté"""
    lus = [os.path.dirname(projet_lu.full(i.filepath, i.library)) for i in bpy.data.images if i.users and i.source == "SEQUENCE" and i.filepath]
    ici, out = os.path.dirname(bpy.data.filepath), []
    for base in dict.fromkeys(filter(None, (ici, rangement.dossier("ralentis")))):
        try:
            L = sorted(os.listdir(base), key=projet_lu.natural)
        except OSError:
            continue
        seul = base == ici and not bpy.data.is_dirty and sum(f.casefold().endswith(".blend") for f in L) == 1
        for f in L:
            d = os.path.join(base, f)
            if not NOM.fullmatch(f) or os.path.islink(d) or not os.path.isdir(d) or any(_memes(d, x) for x in lus):
                continue
            n = poids(d)
            if n:
                out.append((d, n, seul))
    return out


def efface(d):
    """Les images de ce dossier, puis le dossier → fait ou non"""
    if poids(d) is None:
        return False
    try:
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        os.rmdir(d)
    except OSError:                                     # une image ouverte ailleurs, sous Windows
        return False
    return True


def place(n):
    return f"{n / 1e9:.1f} Go" if n >= 1e9 else f"{max(1, round(n / 1e6))} Mo"


class AK_RalentiDossier(bpy.types.PropertyGroup):
    ou: StringProperty()
    octets: FloatProperty()
    oui: BoolProperty(name="Supprimer")


class AK_OT_ralenti_menage(bpy.types.Operator):
    "Effacer du disque les images des ralentis, et des compos affichées sur un objet 3D, que ce projet ne lit plus. La place gagnée s'affiche, et rien ne part sans accord"
    bl_idname = "nemo_kit.ralenti_menage"
    bl_label = "Supprimer les ralentis inutilisés"
    bl_options = {"REGISTER"}                           # des fichiers effacés ne reviennent pas avec une annulation

    dossiers: CollectionProperty(type=AK_RalentiDossier, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.dossiers.clear()
        for i, (d, n, seul) in enumerate(sorted(inutiles(), key=lambda q: -q[1])):
            x = self.dossiers.add()
            x.ou, x.octets, x.oui = d, n, seul and i < VUS      # rien n'est coché sans se voir
        if not self.dossiers:
            self.report({"INFO"}, "Aucun ralenti inutilisé")
            return {"CANCELLED"}
        return context.window_manager.invoke_props_dialog(self, width=420, title="Supprimer les ralentis inutilisés", confirm_text="Effacer", cancel_default=True)

    def draw(self, context):
        l, L = self.layout, list(self.dossiers)
        c = l.column(align=True)
        for x in L[:VUS]:
            c.prop(x, "oui", text=f"{os.path.basename(x.ou)}  ·  {place(x.octets)}", translate=False)
        if len(L) > VUS:
            c.label(text=f"et {len(L) - VUS} de plus")
        l.label(text="Place gagnée : " + place(sum(x.octets for x in L if x.oui)) if any(x.oui for x in L) else "Cocher les dossiers à effacer")
        c = l.column(align=True)
        if bpy.data.is_dirty:
            c.label(text="Enregistrer d'abord : le projet sur le disque peut encore s'en servir.", icon="ERROR")
        c.label(text="Effacement définitif : annuler ne les rendra pas.", icon="ERROR")
        c.label(text="Une copie du projet ou un autre projet peut encore s'en servir.")

    def execute(self, context):
        encore = {d: n for d, n, _seul in inutiles()}   # ce qui sert de nouveau depuis l'ouverture de la fenêtre reste
        L = [x.ou for x in self.dossiers if x.oui and x.ou in encore]
        faits = [d for d in L if efface(d)]
        if len(faits) < len(L):
            self.report({"WARNING"}, "Certains dossiers n'ont pas pu être effacés")
        elif faits:
            self.report({"INFO"}, f"{place(sum(encore[d] for d in faits))} libérés sur le disque")
        return {"FINISHED"} if faits else {"CANCELLED"}


FIND = [("Supprimer les ralentis inutilisés…", "place disque, nettoyer, images d'une compo sur un objet 3D, purge, effacer les images du ralenti, disk space, clean up", "nemo_kit.ralenti_menage", {}, 0)]


def register():
    bpy.utils.register_class(AK_RalentiDossier)
    bpy.utils.register_class(AK_OT_ralenti_menage)


def unregister():
    bpy.utils.unregister_class(AK_OT_ralenti_menage)
    bpy.utils.unregister_class(AK_RalentiDossier)
