"""Les versions légères des vidéos, à l'écran : les créer dans un second Blender pendant qu'on travaille, les montrer ou non, les jeter"""
import os
import subprocess
import bpy
from bpy.props import EnumProperty
from . import ipad, legeres, legeres_fils, machine, projet_ligne, temps_video
from .fx_noeuds import image_node
from .rendu_fond import redessine

FILE, RATES = [], []                                    # ce qui se fabrique, une vidéo à la fois ; ce qui n'a pas pu l'être


class Fabrique:
    """Une version légère en route. Elle s'écrit à côté et ne prend son nom qu'une fois finie"""

    def __init__(self, img):
        self.src, self.out, self.n = legeres.entier(img), legeres.cible(legeres.entier(img)), img.frame_duration
        self.wh, self.p = legeres.petite(*legeres.taille(img)), None
        self.tmp, self.suivi = f"{self.out[:-4]}.{os.getpid()}.mov", f"{self.out[:-4]}.{os.getpid()}.txt"

    def part(self):
        self.p = subprocess.Popen([bpy.app.binary_path, "--background", "--factory-startup", "--python-exit-code", "1", "--python", legeres_fils.__file__, "--", self.src, self.tmp, *map(str, (*self.wh, self.n)), self.suivi],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **machine.HUSH)

    def part_faite(self):
        try:
            with open(self.suivi, encoding="utf-8") as f:
                return min(1, int(f.read() or 0) / self.n)
        except (OSError, ValueError):
            return 0

    def ferme(self, garde=False):
        if self.p and self.p.poll() is None:
            self.p.kill()
            self.p.wait()
        if garde:
            os.replace(self.tmp, self.out)
        for p in (self.tmp, self.suivi):
            if os.path.isfile(p):
                os.remove(p)


def ajoute(L):
    """Met ces vidéos dans la file → combien s'y ajoutent"""
    deja = {q.src for q in FILE}
    new = [i for i in L if legeres.entier(i) not in deja and legeres.cible(legeres.entier(i)) and not legeres.prete(i)]
    FILE.extend(Fabrique(i) for i in new)
    if new and not bpy.app.timers.is_registered(_tic):
        RATES.clear()
        bpy.app.timers.register(_tic, first_interval=.1, persistent=True)
    return len(new)


def _tic():
    if not FILE:
        return None
    q = FILE[0]
    if q.p is None:
        q.part()
    elif q.p.poll() is not None:
        FILE.pop(0)
        bon = q.p.returncode == 0 and os.path.isfile(q.tmp)
        q.ferme(bon)
        if bon:
            legeres.accorde()
        else:
            RATES.append(os.path.basename(q.src))
    redessine()
    return .3 if FILE else None


def arrete():
    while FILE:
        FILE.pop().ferme()


# ---------------------------------------------------------------- les commandes
def _calques(context):
    """Les vidéos des calques choisis"""
    L = [image_node(temps_video.source(o) or o) for o in context.selected_objects if o.type == "MESH"]
    L = {legeres.entier(n.image) for n in L if n and n.image and n.image.source == "MOVIE"}
    return [i for i in legeres.videos() if legeres.entier(i) in L]


def _projet():
    """Les vidéos choisies dans le panneau Projet"""
    L = {x.path for x in projet_ligne.picked() if x.kind == "MOVIE"}
    return [i for i in legeres.videos() if legeres.entier(i) in L]


class AK_OT_legeres(bpy.types.Operator):
    "Versions légères des vidéos"
    bl_idname = "nemo_kit.legeres"
    bl_label = "Versions légères des vidéos"
    do: EnumProperty(items=[("LAYER", "Pour les calques choisis", "Fabrique une copie plus petite de la vidéo, sans bloquer Blender. Elle prend sa place pendant le travail ; l'export se sert toujours de la vraie"),
                            ("MEDIA", "Pour les vidéos choisies dans le panneau Projet", "Fabrique une copie plus petite de ces vidéos, sans bloquer Blender. L'export se sert toujours des vraies"),
                            ("HEAVY", "Pour toutes les vidéos lourdes", "Celles de plus de 1920 points de large ou de haut, et celles qui demandent beaucoup au disque"),
                            ("STOP", "Arrêter", "Arrête la fabrication. Les versions légères déjà finies restent"),
                            ("DELETE", "Supprimer celles des calques choisis", "Rend leur place aux vraies vidéos, et libère le disque"),
                            ("CLEAR", "Supprimer celles de ce projet", "Rend leur place aux vraies vidéos, et libère le disque"),
                            ("OK", "Fermer", "Fermer ce message")], options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        q = p.bl_rna.properties["do"].enum_items[p.do]
        return q.description or q.name

    def execute(self, context):
        if self.do in {"STOP", "OK"}:
            arrete()
            RATES.clear()
        elif self.do in {"DELETE", "CLEAR"}:
            L = [i for i in (_calques(context) if self.do == "DELETE" else legeres.videos()) if legeres.prete(i)]
            for i in L:
                legeres.efface(i)
            self.report({"INFO"}, f"Versions légères supprimées : {len(L)}")
        elif machine.IPAD:
            self.report({"WARNING"}, ipad.sans_programme("Fabriquer une version légère"))
            return {"CANCELLED"}
        else:
            L = _calques(context) if self.do == "LAYER" else _projet() if self.do == "MEDIA" else [i for i in legeres.videos() if legeres.lourde(i)]
            if not L:
                self.report({"INFO"}, "Aucune vidéo lourde dans ce projet" if self.do == "HEAVY" else "Choisir d'abord un calque vidéo" if self.do == "LAYER" else "Aucune vidéo choisie")
                return {"CANCELLED"}
            if not ajoute(L):
                self.report({"INFO"}, "Ces vidéos ont déjà leur version légère")
        redessine()
        return {"FINISHED"}


class AK_MT_legeres(bpy.types.Menu):
    bl_label = "Versions légères des vidéos"

    def draw(self, context):
        l, a = self.layout, context.preferences.addons.get(__package__)
        l.operator("nemo_kit.legeres", text="Créer pour les calques choisis").do = "LAYER"
        l.operator("nemo_kit.legeres", text="Créer pour toutes les vidéos lourdes").do = "HEAVY"
        l.separator()
        if a:
            l.prop(a.preferences, "legeres", text="Montrer les versions légères")
        l.separator()
        l.operator("nemo_kit.legeres", text="Supprimer celles des calques choisis").do = "DELETE"
        l.operator("nemo_kit.legeres", text="Supprimer celles de ce projet").do = "CLEAR"


def bouton(l):
    """Au-dessus de la compo : la fabrication en cours, et un rappel tant que la vue montre une version légère"""
    r = l.row(align=True)
    if FILE:
        r.label(text=f"Version légère : {round(100 * FILE[0].part_faite())} %" + (f" ({len(FILE)})" if len(FILE) > 1 else ""), icon="FILE_MOVIE")
        r.operator("nemo_kit.legeres", text="", icon="X").do = "STOP"
    elif RATES:
        r.label(text=f"Version légère impossible : {RATES[0]}", icon="ERROR")
        r.operator("nemo_kit.legeres", text="", icon="X").do = "OK"
    elif any(legeres.VRAIE in i for i in bpy.data.images):
        r.ui_units_x = 6.5
        r.menu("AK_MT_legeres", text="Vidéos légères", icon="FILE_MOVIE")


FIND = [("Versions légères pour toutes les vidéos lourdes", "proxy, proxies, mandataire, créer un proxy, vidéo 4K qui rame, lecture saccadée, basse résolution, alléger", "nemo_kit.legeres", {"do": "HEAVY"}, 0),
        ("Version légère de cette vidéo", "proxy, create proxy, mandataire, basse résolution", "nemo_kit.legeres", {"do": "LAYER"}, 0)]
classes = (AK_OT_legeres, AK_MT_legeres)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    if bpy.app.timers.is_registered(_tic):
        bpy.app.timers.unregister(_tic)
    arrete()
    for c in classes:
        bpy.utils.unregister_class(c)
