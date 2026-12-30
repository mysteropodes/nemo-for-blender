"""Les leçons des parcours guidés, suite : des entrées et des sorties toutes faites, pour les lettres d'un texte puis pour n'importe quel calque"""
import bpy
from . import fx_pile, panes, parcours_lieux as at, presets_vitrine, text_range_ui
from .parcours_gestes import SCA, Course, S, Step, every, head, keys, more, pick, playing, quiet, shows, take, yes
from .parcours_lieux import obj, shape, words
from .reperes import T

WORD, SUN = "Bonjour", "Soleil"
TEXT, PRESETS = text_range_ui.AK_PT_text_presets.bl_category, presets_vitrine.AK_PT_prereglages.bl_category        # les volets, sous le nom qu'ils portent
FAR = 60                                                # l'image où la sortie commence


# ================================================================ Des lettres qui arrivent une à une
def one_word(s):
    words(WORD, 190, (640, 380))


def animators():
    return tuple(i for i, *_ in fx_pile.stack(obj(WORD))) if obj(WORD) else ()


def panel(out):
    """Le volet Texte, réglé sur Apparition ou sur Disparition, lettre par lettre"""
    wm = bpy.context.window_manager
    panes.show(bpy.context, TEXT)
    wm.ak_txt_by, wm.ak_txt_rayon = "0", "0"
    wm.ak_txt_out = "OUT" if out else "IN"
    return every(pick(WORD), take("SELECT"))


def risen(out=False):
    """Le mot a son entrée"""
    done = panel(out)
    if not animators():
        head(0)
        bpy.ops.nemo_kit.animate_text(style="UP", by="0", out="IN")
        done = True
    return done


def gone():
    """Le mot a aussi sa sortie"""
    done = risen(True)
    if len(animators()) < 2:
        head(FAR)
        bpy.ops.nemo_kit.animate_text(style="FADE", by="0", out="OUT")
        done = True
    return every(done, head(0))


card = lambda: at.pane(TEXT, "AK_PT_text_presets")
later = lambda was, now: now != was and FAR - 10 <= now <= FAR + 15


def rested():
    """L'image montrée, la lecture arrêtée : une lecture qui passe par là n'est pas un clic dans la règle"""
    return 0 if playing() else S().frame_current


letters_in = Course("texte_anime", "Un texte lettre par lettre", one_word, [
    Step("Fais monter les lettres", "Dans Animer un texte, clique sur Monte. Chaque lettre arrive après la précédente.",
         card, animators, more, lambda: every(panel(False), head(0))),
    Step("Regarde", "Lance la lecture. Les clés sont sous le calque : tire-les pour aller plus vite ou plus lentement.",
         lambda: at.play(), playing, yes, lambda: every(risen(), head(0))),
    Step("Va plus loin", "Arrête la lecture, puis clique dans la règle, vers 2 secondes : la sortie commencera ici.",
         lambda: at.ruler(FAR), rested, later, lambda: every(risen(), head(30))),
    Step("Passe à la sortie", "Clique sur Disparition : les mêmes boutons font maintenant partir les lettres.",
         card, lambda: bpy.context.window_manager.ak_txt_out, lambda was, now: now == "OUT" != was, lambda: every(risen(), S().frame_current < FAR - 10 and head(FAR))),
    Step("Fais-les partir", "Clique sur Fondu. Les deux animations s'ajoutent.",
         card, animators, more, lambda: every(risen(True), S().frame_current < FAR - 10 and head(FAR))),
    Step("Regarde le tout", "Relance la lecture : le mot arrive, reste, puis s'en va.",
         lambda: at.play(), playing, yes, lambda: every(quiet(), gone())),
], end="Mots et Lignes animent par groupes. Le menu des familles en cache bien d'autres.", tip="Faire arriver puis partir les lettres d'un mot")


# ================================================================ Des préréglages pour tous les calques
def one_sun(s):
    shape(SUN, "ELLIPSE", 520, (640, 370), at.SUN)


def scale_keys():
    return keys(SUN, SCA)


def shelf(word, group):
    """La liste des préréglages, cherchée sur ce nom, le soleil choisi"""
    from . import presets_rayon as rayon
    panes.show(bpy.context, PRESETS)
    wm, word = bpy.context.window_manager, rayon.title(rayon.number(word, group))
    if wm.ak_pre_search != word:
        wm.ak_pre_search = word
    return every(pick(SUN), take("SELECT"))


def grown():
    """Le soleil a son entrée"""
    done = every(pick(SUN), take("SELECT"))
    if not scale_keys():
        head(0)
        bpy.ops.nemo_kit.preset_apply(name="Grandir", group="Entrées")
        done = True
    return done


def shrunk():
    """Puis sa sortie"""
    done = grown()
    if max(scale_keys(), default=0) < FAR - 10:
        head(FAR)
        bpy.ops.nemo_kit.preset_apply(name="Rapetisser", group="Sorties")
        done = True
    return done


def folded():
    """Les lignes du soleil repliées, à un moment où il se voit"""
    done = every(shrunk(), head(FAR // 2))
    if T().shown(obj(SUN)):
        T().show(obj(SUN), ())
        return True
    return done


stock = lambda: at.pane(PRESETS, "AK_PT_prereglages")

presets = Course("prereglages", "Animations toutes faites", one_sun, [
    Step("Pose une entrée", "Clique sur Grandir. Elle part de la tête de lecture. Le champ du haut cherche dans tous les préréglages.",
         stock, scale_keys, more, lambda: every(shelf("Grandir", "Entrées"), head(0))),
    Step("Va plus loin", "Clique dans la règle, vers 2 secondes.",
         lambda: at.ruler(FAR), rested, later, lambda: every(grown(), head(30))),
    Step("Pose une sortie", "Clique sur Rapetisser. Elle s'ajoute après l'entrée.",
         stock, lambda: max(scale_keys(), default=0), lambda was, now: now > was, lambda: every(grown(), shelf("Rapetisser", "Sorties"), S().frame_current < FAR - 10 and head(FAR))),
    Step("Regarde", "Lance la lecture.",
         lambda: at.play(), playing, yes, lambda: every(shrunk(), head(0))),
    Step("Retrouve les clés", "La souris sur la timeline, appuie sur ‹U›. Ce sont des clés ordinaires : tout se retouche.",
         lambda: at.line(SUN), lambda: shows(SUN, SCA), yes, folded),
], end="Enregistrer la sélection, dans ce volet, garde tes propres animations pour tes autres projets.", tip="Une entrée et une sortie d'un clic, sur n'importe quel calque")
