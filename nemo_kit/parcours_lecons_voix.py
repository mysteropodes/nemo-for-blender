"""Une leçon des parcours guidés : nettoyer une voix, lui donner un timbre, revenir au son d'origine. La voix d'exemple est calculée ici, avec son souffle"""
import os
import bpy
import numpy as np
from . import footage, micro, panes, parcours_lieux as at, son_propre
from .parcours_gestes import Course, S, Step, every, head, pick, playing, quiet, take, yes
from .parcours_lieux import obj, shape, words

VOICE, PROPS = "Voix d'exemple", "Propriétés"
NET, REGLE = (80, 1, 1), (4, -2, 3, 1, 50, 70, 0, 0)    # ce que la leçon règle à la place de la personne, si elle a sauté l'étape


def hum():
    """Quatre secondes d'une voix de synthèse qui parle par syllabes, faible, dans un souffle de ventilateur"""
    r = micro.RATE
    t, g = np.arange(r * 4) / r, np.random.default_rng(5)
    mots = np.clip(np.sin(2 * np.pi * .55 * t) * 5, 0, 1) * (.35 + .65 * np.sin(2 * np.pi * 2.6 * t) ** 2)
    ton = 2 * np.pi * np.cumsum(125 + 22 * np.sin(2 * np.pi * .4 * t) + 6 * np.sin(2 * np.pi * 2.6 * t)) / r
    bouche = 520 + 260 * np.sin(2 * np.pi * 1.3 * t)      # la bouche s'ouvre et se ferme : le timbre change
    voix = sum(np.sin(k * ton) / k ** .6 * (np.exp(-((k * 125 - bouche) / 180) ** 2) + .35 * np.exp(-((k * 125 - bouche * 2.6) / 260) ** 2)) for k in range(1, 26))
    return (voix * mots * .05 + g.normal(size=len(t)) * .006).astype(np.float32)


def one_voice(s):
    shape("Pastille", "ROUND", 420, (640, 360), at.SKY)
    words("Bonjour", 90, (640, 360))
    p = os.path.join(bpy.app.tempdir, VOICE + ".wav")      # part avec Blender : rien ne reste dans les dossiers de la personne
    micro.ecrit(p, hum())
    s.frame_set(s.frame_start)
    footage.add_sound(bpy.context, p).name = VOICE


def ready(net, regle):
    """La voix choisie, ses lignes en vue, au moins aussi avancée que l'étape l'attend"""
    quiet()                                             # la lecture d'une étape d'avant
    panes.show(bpy.context, PROPS)
    done, o = every(pick(VOICE), take("SELECT")), obj(VOICE)
    if o and [bool(a) for a in son_propre.lus(o)] != [bool(net), bool(regle)]:
        if net or regle:
            try:
                g = son_propre.fabrique(son_propre.vrai(o), net, regle)
                while True:
                    next(g)
            except StopIteration as e:
                son_propre.donne(o, e.value, net, regle, S())
        else:
            son_propre.rend(o, S())
        done = True
    return done


def state():
    o = obj(VOICE)
    return son_propre.lus(o) if o else (None, None)


rows = lambda: at.pane(PROPS, "AK_PT_selected")
cleaned = lambda: state()[0] is not None
toned = lambda: state()[1] is not None

voicing = Course("voix", "Une voix plus propre", one_voice, [
    Step("Écoute la voix", "Un ventilateur souffle derrière, et on l'entend mal. Lance la lecture.",
         lambda: at.play(), playing, yes, lambda: every(pick(VOICE), take("SELECT"), head(0))),
    Step("Nettoie-la", "Dans Propriétés, ligne Voix, clique sur Nettoyer…, puis sur Nettoyer dans la fenêtre.",
         rows, cleaned, yes, lambda: ready(None, None)),
    Step("Donne-lui un timbre", "Ligne Timbre, clique sur Régler…, prends Voix de radio dans Style, puis clique sur Régler.",
         rows, toned, yes, lambda: ready(NET, None)),
    Step("Écoute la différence", "Lance la lecture : le souffle est parti, la voix est plus forte et plus dense.",
         lambda: at.play(), playing, yes, lambda: every(ready(NET, REGLE), head(0))),
    Step("Reviens en arrière", "La flèche au bout de la ligne Timbre rend le son d'origine : il n'a jamais été touché.",
         rows, lambda: state() == (None, None), yes, lambda: ready(NET, REGLE)),
], end="Pour ta propre voix : Voix au micro…, dans le menu Nouveau. Elle s'enregistre pendant que la compo se lit.", tip="Retirer le bruit d'une voix, la mettre au bon niveau et lui donner un timbre")
