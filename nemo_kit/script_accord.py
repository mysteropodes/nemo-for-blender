"""L'accord demandé avant qu'un script n'écrive un fichier, ne lance une commande ou n'enregistre : la question est posée, dessinée et reçue
par le kit. Le script attend la réponse sans figer Blender."""
import hashlib
import re
import secrets
from .cherche import CMDS
from .fichiers import keep, store

FILE = "scripts_accords.json"                           # une liste neuve : celle de la 0.8.5 et d'avant n'est plus lue, chaque script redemande une fois
WHAT = {"write": "écrire ou modifier des fichiers", "system": "lancer une commande sur cet ordinateur", "launch": "ouvrir un fichier ou une application", "save": "enregistrer le projet"}
EXPORTS = {"nemo_kit.export", "nemo_kit.web"}          # les commandes de menu qui écrivent un film ou une image
NO, ONCE, ALWAYS = 0, 1, 2
LONG = 700


def key(run):
    """Ce que « toujours » retient : ce code-là, à cet endroit-là. Un fichier modifié ou remplacé redemande"""
    return ("code" if run.code is None else "bouton") + ":" + hashlib.sha256(run.text.encode("utf-8", "replace")).hexdigest() + (":" + run.path if run.code is None else "")


def shown(target):
    """Ce que le script demande, sur une seule coulée. Trop long, on en voit le début, la fin et la taille"""
    s = re.sub(r"[^\S\n]+", " ", str(target).replace("\r\n", "\n").replace("\r", "\n"))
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
    return Answer(run.asked[i]) if what == "click" and i in run.asked else None


def allow(run, what, target):
    if what in run.ok or what in store(FILE, {})[1].get(key(run), []):
        return True
    r = ask(run, "Autorisation", [f"Le script « {run.name} » veut {WHAT[what]} :", shown(target)], [("Refuser", NO), ("Autoriser cette fois", ONCE), ("Toujours pour ce script", ALWAYS)])
    if r is None:
        raise ValueError("arrêté")
    if r == NO:
        raise ValueError("refusé par l'utilisateur")
    run.ok.add(what)
    if r == ALWAYS:
        d = store(FILE, {})[1]
        d[key(run)] = sorted({*d.get(key(run), []), what})
        keep(FILE, d)
    return True


def menu(run, i):
    """Une commande de menu qui écrit un fichier se demande aussi"""
    if i >= 900000 and i - 900000 < len(CMDS) and CMDS[int(i) - 900000][2] in EXPORTS:
        allow(run, "write", CMDS[int(i) - 900000][0])
