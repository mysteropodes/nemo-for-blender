"""L'accord demandé avant qu'un script n'écrive un fichier, ne lance une commande ou n'enregistre : la question est posée, dessinée et reçue
par le kit. Le script attend la réponse sans figer Blender."""
import hashlib
import os
import re
import secrets
import time
import unicodedata
import bpy
from . import machine, rangement
from .cherche import CMDS
from .fichiers import keep, store

FILE = "scripts_accords.json"                           # une liste neuve : celle de la 0.8.5 et d'avant n'est plus lue, chaque script redemande une fois
WHAT = {"write": "écrire ou modifier des fichiers", "system": "lancer une commande sur cet ordinateur", "launch": "ouvrir un fichier ou une application", "save": "enregistrer le projet",
        "delete": "mettre un fichier à la corbeille", "network": "lire un fichier sur un autre ordinateur", "menu": "lancer une commande du menu"}
EACH = {"system", "launch", "menu"}                    # « cette fois » n'y vaut que pour une seule
# les commandes de menu qui ne touchent qu'à la compo ouverte ; toute autre se demande
FREE = {"nemo_kit." + n for n in """add_layer animate_text arrange bouche camera camera_pose canvas_view cascade col_fit columns connect copies duplicate ease ease_do explode_shape explode_text expr expr_text expression
folder follow_path frames fx_add fx_last go_time graph_switch group_3d index jeu jeu_suivre join_shapes key_label keys_kind keys_speed lay_out layer_3d layer_marker layer_rename layer_split layers_do letters marker marker_color marker_copy
marker_paste markers_clear masque matte mode2d nul_trace nuls pace parents pelure_do physics physics_role point_nulls poses poses_free reset_transform reveal reveal_more reveal_sound rulers show_effects show_text show_track snap solid sound_fade sound_keys
sound_react spring stretch switch tempo_marks text_vertical time tool track_matte traits_calque traj_hand trajectory tremble unhook work work_area comp comp_new comp_settings espace maximize pairs palette palette_open pane pane_show graph_native help_keys tempo tempo_show tempo_tap press voir vue3d""".split()}
DELAY = .5                                             # secondes avant qu'une question réponde : un double clic commencé avant elle ne la valide pas
NO, ONCE, ALWAYS = 0, 1, 2
LONG = 700


def key(run):
    """Ce que « toujours » retient : ce code-là, à cet endroit-là. Un fichier modifié ou remplacé redemande"""
    return ("code" if run.code is None else "bouton") + ":" + hashlib.sha256(run.text.encode("utf-8", "replace")).hexdigest() + (":" + run.path if run.code is None else "")


def shown(target):
    """Ce que le script demande, sur une seule coulée. Trop long, on en voit le début, la fin et la taille ; ce qui ne se voit pas est écrit en clair"""
    s = re.sub(r"[ \t\u00a0]+", " ", str(target).replace("\r\n", "\n").replace("\r", "\n"))
    s = "".join(c if c == "\n" or unicodedata.category(c)[0] != "C" and c not in "\u2028\u2029" else f"\\u{ord(c):04x}" for c in s)
    s = re.sub(r"\s*\n\s*", " ⏎ ", s.strip())
    return s if len(s) <= LONG else f"{s[:LONG - 250]} […] {s[-250:]} ({len(s)} caractères)"


def _part(i, kind, text="", inside=()):
    return {"id": i, "t": kind, "s": text, "en": True, "vi": True, "or": "column", "b": None, "tip": "", "c": list(inside)}


def ask(run, title, lines, choices):
    """Pose la question et attend. Rend la valeur du bouton choisi, ou None si le script s'arrête. Se lance depuis le fil du script"""
    first = secrets.randbelow(1 << 30) + (1 << 20)      # des numéros neufs à chaque question
    answers = {first + 1 + k: v for k, (_t, v) in enumerate(choices)}
    keys = _part(first + 90, "group", "", [_part(i, "button", t) for i, (t, _v) in zip(answers, choices)])
    old = run.ui, run.wait
    run.since = time.monotonic()
    run.ui, run.wait, run.asked = [_part(first, "window", title, [*(_part(first + 50 + k, "statictext", t) for k, t in enumerate(lines)), keys])], first, answers
    try:
        while not run.stop:
            run.asks.put(("idle", None))
            job = run.jobs.get()
            if job is None:
                run.stop = True
            elif isinstance(job, Answer):
                return job.value
        return None
    finally:
        run.asked = None
        run.ui, run.wait = old


class Answer:                                          # ce que le bouton cliqué fait passer au script
    def __init__(self, value):
        self.value = value


def reply(run, i, what):
    """Un clic pendant qu'une question attend : seuls ses propres boutons comptent. Rend la réponse à donner au script, ou None"""
    return Answer(run.asked[i]) if what == "click" and i in run.asked and time.monotonic() - run.since >= DELAY else None


# ---------------------------------------------------------------- où un script ne va jamais
def real(p):
    """Le vrai chemin, liens suivis"""
    return machine.slashes(os.path.realpath(p))


def beside(p):
    """Le vrai dossier, et ce nom dedans : on jette ou renomme un lien, pas ce qu'il montre"""
    p = os.path.abspath(p)
    return machine.slashes(os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p)))


def homes():
    """Les réglages du kit, ceux de Blender et les extensions. Se lit dans le fil de Blender"""
    L = [rangement.dossier(), os.path.dirname(os.path.abspath(__file__)), *(bpy.utils.user_resource(k) for k in ("CONFIG", "SCRIPTS", "EXTENSIONS")), *bpy.utils.script_paths(),
         bpy.utils.resource_path("LOCAL"), os.path.dirname(bpy.app.binary_path), *(r.directory for r in bpy.context.preferences.extensions.repos)]
    return {real(p).rstrip("/").casefold() for p in L if p}


def closed(run, *paths):
    """Un script qui écrirait là se donnerait lui-même ses accords, ou du code à lancer au prochain démarrage"""
    for p in paths:
        q = real(p).rstrip("/").casefold()
        if any(q == h or q.startswith(h + "/") or h.startswith(q + "/") for h in run.homes):
            raise ValueError("ce dossier est réservé à Blender et à Nemo Kit : un script n'y écrit pas")


def server(path, p):
    """Windows : l'autre ordinateur que ce chemin ferait lire, si ce n'est pas celui du script lui-même. Le lire lui donne le nom de session"""
    q = p.replace("\\", "/")
    if not machine.WIN or not q.startswith("//"):
        return ""
    host = q[2:].split("/")[0].lower()
    return "" if path.replace("\\", "/").lower().startswith("//" + host + "/") else host


def far(run, p):
    if not isinstance(p, str):
        raise ValueError("un chemin est un texte")
    if machine.WIN and re.match(r"//([?.]/|[^/]+/[a-z]\$)", p.replace("\\", "/"), re.I):      # une autre écriture du disque de cet ordinateur
        raise ValueError("écrire ce chemin comme d'habitude, avec la lettre du disque")
    host = server(run.path, p)
    if host:
        allow(run, "network", "//" + host)
    return p


# ---------------------------------------------------------------- demander
def allow(run, what, target):
    target = str(target)
    if (what, target) in run.ok or what in store(FILE, {})[1].get(key(run), []):
        return True
    if (what, target) in run.no or len(run.no) > 2:     # refusé : il ne redemande pas en boucle. Un clic de l'utilisateur dans le script efface ces refus
        raise ValueError("refusé par l'utilisateur")
    r = ask(run, "Autorisation", [f"Le script « {shown(run.name)} » veut {WHAT[what]} :", shown(target)], [("Refuser", NO), ("Autoriser cette fois", ONCE), ("Toujours pour ce script", ALWAYS)])
    if r is None:
        raise ValueError("arrêté")
    if r == NO:
        run.no.add((what, target))
        raise ValueError("refusé par l'utilisateur")
    if what not in EACH:
        run.ok.add((what, target))
    if r == ALWAYS:
        d = store(FILE, {})[1]
        d[key(run)] = sorted({*d.get(key(run), []), what})
        keep(FILE, d)
    return True


def menu(run, i):
    """Une commande de menu qui sort de la compo se demande aussi"""
    if i >= 900000 and i - 900000 < len(CMDS) and CMDS[int(i) - 900000][2] not in FREE:
        allow(run, "menu", CMDS[int(i) - 900000][0])
