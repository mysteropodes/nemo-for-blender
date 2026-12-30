"""Donner un avis : un petit panneau du menu Aide envoie le message sur la page GitHub de Nemo Kit, sans compte, par le relais du projet.
Il peut aussi ouvrir la fiche déjà remplie dans le navigateur. On voit tout ce qui part avant d'envoyer, et rien ne part sans un clic."""
import json
import platform
import threading
import urllib.error
import urllib.parse
import urllib.request
import bpy
from bpy.props import BoolProperty, EnumProperty, PointerProperty, StringProperty
from . import actions, langue, machine, updates

PAGE = "https://github.com/{}/nemo-for-blender/issues"
DOCS = "https://{}.github.io/nemo-for-blender/"           # l'aide en ligne : l'anglais à la racine, le français dans fr/
RELAY = "https://nemo-feedback.mysteropodes-auth.workers.dev/issue"  # le relais garde la clé GitHub : le kit n'en contient aucune
LABEL = {"BUG": "bug", "IDEA": "idée", "OTHER": "avis"}
LONG = 6000                                                         # au-delà, certains navigateurs coupent l'adresse
KINDS = [("BUG", "Un problème", "Quelque chose ne marche pas ou s'affiche mal"),
         ("IDEA", "Une idée", "Une chose que fait un autre logiciel, ou qui te manque"),
         ("OTHER", "Un avis", "Ce qui te plaît, ce qui te gêne, une question")]
VIA = [("SEND", "Envoyer d'ici", "Le message part directement, sans compte GitHub"),
       ("WEB", "Ouvrir sur GitHub", "La fiche s'ouvre dans le navigateur, déjà remplie : tu peux y ajouter des images. Il faut un compte GitHub")]
LINES = ("l1", "l2", "l3", "l4")
S = {"job": None, "out": None}


class AK_Feedback(bpy.types.PropertyGroup):
    kind: EnumProperty(name="Type", items=KINDS)
    title: StringProperty(name="Titre", description="En une phrase", maxlen=120)
    l1: StringProperty(name="Ligne 1", maxlen=1000)
    l2: StringProperty(name="Ligne 2", maxlen=1000)
    l3: StringProperty(name="Ligne 3", maxlen=1000)
    l4: StringProperty(name="Ligne 4", maxlen=1000)
    steps: BoolProperty(name="Joindre mes actions", description="Les commandes utilisées, avec leurs réglages. Ni nom de calque ou de fichier, ni texte tapé", default=True)
    see: BoolProperty(name="Voir la liste", description="Relire les actions avant l'envoi")
    via: EnumProperty(name="Envoi", items=VIA)


def draft():
    return bpy.context.window_manager.ak_feedback


def text(d):
    return "\n".join(t for t in (getattr(d, k).strip() for k in LINES) if t)


def versions():
    """Ce qu'on joint pour s'y retrouver : des numéros de version, jamais un nom de fichier, de dossier ou de personne"""
    v = ["Nemo Kit " + updates.mine(), "Blender " + bpy.app.version_string]
    mac = platform.mac_ver()[0]
    v.append(("iPad" if machine.IPAD else "macOS " + mac if mac else platform.system() + " " + platform.release()) + " " + platform.machine())
    return ", ".join(v)


def shown(d):
    """Les actions ne sont jointes que quand le panneau les montre : pour un problème, ou après un enregistrement"""
    return d.kind == "BUG" or bool(actions.S["steps"])


def trail(d):
    """Les actions à joindre : celles qu'on a enregistrées, sinon les dernières commandes"""
    if not d.steps or not shown(d):
        return []
    return actions.lines() or actions.recent()


def fence(steps):
    return "```\n" + "\n".join(s.replace("```", "'''") for s in steps) + "\n```" if steps else ""


def payload(d):
    """Ce qui part par le relais, au format qu'attend celui de Nemo : titre, texte, étiquettes"""
    note, steps = text(d), trail(d)
    body = [note or d.title.strip(), "", "**Versions**", versions()]
    if steps:
        body += ["", "**Recorded actions**" if actions.S["steps"] else "**Last commands**", fence(steps)]
    return {"project": "nemo-for-blender", "title": "[Nemo Kit] " + (d.title.strip() or note.split("\n")[0])[:200], "body": "\n".join(body)[:29000], "labels": ["pending", "nemo-kit", LABEL[d.kind]]}


def address(d):
    """L'adresse de la fiche déjà remplie. Les noms des champs sont ceux des modèles du dépôt (.github/ISSUE_TEMPLATE)"""
    note, steps = text(d), trail(d)
    base = PAGE.format(updates.OWNER) + "/new?"
    while True:
        full = (note + "\n\n" + fence(steps)).strip()
        q = {"title": d.title.strip()}
        if d.kind == "BUG":
            q.update(template="bug.yml", steps=full, versions=versions())
        elif d.kind == "IDEA":
            q.update(template="feature.yml", need=note)
        else:
            q.update(body=(note + "\n\n" + versions()).strip())
        u = base + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)
        if len(u) <= LONG or not (steps or note):
            return u
        if steps:
            steps = steps[max(1, len(steps) // 5):]                 # les plus anciennes d'abord : la fin raconte le problème
        else:
            note = note[:int(len(note) * .8)]


def _post(data):
    try:
        r = urllib.request.Request(RELAY, json.dumps(data).encode(), {"Content-Type": "application/json", "User-Agent": "Nemo-Kit"})
        with urllib.request.urlopen(r, timeout=20) as a:
            S["out"] = ("ok", "") if json.loads(a.read(100_000)).get("ok") else ("error", "")
    except urllib.error.HTTPError as e:
        try:
            why = str(json.loads(e.read(10_000)).get("error", ""))
        except ValueError:
            why = ""
        S["out"] = ("error", why[:120] or str(e.code))
    except Exception as e:                              # pas de réseau, relais absent… : le message reste dans le panneau
        S["out"] = ("error", str(e)[:120])


def _say(title, lines, icon):
    w = bpy.context.window_manager.windows[0]

    def draw(self, context):
        for t in lines:
            self.layout.label(text=t)
    with bpy.context.temp_override(window=w):
        bpy.context.window_manager.popup_menu(draw, title=title, icon=icon)


def _poll():
    if S["job"] and S["job"].is_alive():
        return .2
    S["job"] = None
    kind, why = S["out"] or ("error", "")
    S["out"] = None
    if kind == "ok":
        empty()
        _say("Avis envoyé, merci !", ["Il est arrivé sur la page GitHub du projet."], "CHECKMARK")
    else:
        _say("L'avis n'est pas parti", [why, "Ton message est gardé : Aide › Donner un avis, puis réessaie ou choisis « Ouvrir sur GitHub »."], "ERROR")
    updates._redraw()


def empty():
    d = draft()
    for k in ("title", *LINES):
        setattr(d, k, "")
    d.see = False
    actions.S["steps"] = []


class AK_OT_feedback(bpy.types.Operator):
    "Signaler un problème, proposer une idée ou donner un avis sur Nemo Kit"
    bl_idname = "nemo_kit.feedback"
    bl_label = "Donner un avis"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        actions.stop()
        return context.window_manager.invoke_props_dialog(self, width=460, title="Donner un avis sur Nemo Kit", confirm_text="Envoyer")

    def draw(self, context):
        l, d = self.layout, draft()
        l.row().prop(d, "kind", expand=True)
        l.label(text="En une phrase")
        l.prop(d, "title", text="")
        if d.kind == "BUG":
            l.label(text="Ce que tu as fait, et ce qui s'est passé")
        elif d.kind == "IDEA":
            l.label(text="Ce que tu voudrais faire")
        else:
            l.label(text="Ton avis")
        c = l.column(align=True)
        for k in LINES:
            c.prop(d, k, text="")
        if shown(d):
            l.separator()
            self.actions(l, d)
        l.separator()
        l.row().prop(d, "via", expand=True)
        c = l.column(align=True)
        c.enabled = False
        c.label(text=versions(), icon="INFO")
        if d.via == "WEB":
            c.label(text="Tu relis et tu publies sur la page GitHub, avec ton compte.")
        else:
            c.label(text="Le message et cette ligne pourront être lus sur GitHub. N'y mets rien de privé.")
        if d.via == "SEND" and not bpy.app.online_access:
            c = l.column(align=True)
            c.label(text="Blender n'a pas accès à Internet : choisis « Ouvrir sur GitHub »,", icon="ERROR")
            c.label(text="ou active Préférences › Système › Accès en ligne.", icon="BLANK1")

    def actions(self, l, d):
        r = l.row()
        r.prop(d, "steps")
        n = len(actions.S["steps"])
        if n:
            r.label(text=f"{n} actions enregistrées")
        else:
            r.label(text="Tes dernières commandes")
        r = l.row(align=True)
        if n:
            r.operator("nemo_kit.record", text="Refaire l'enregistrement", icon="RADIOBUT_ON")
        else:
            r.operator("nemo_kit.record", text="Enregistrer mes actions", icon="RADIOBUT_ON")
        r.prop(d, "see", toggle=True, icon="HIDE_OFF")
        if d.see:
            c = l.box().column(align=True)
            c.scale_y = .8
            t = trail(d)
            if len(t) > 16:
                c.label(text=f"… et {len(t) - 16} plus anciennes, jointes aussi")
            for t in t[-16:]:
                c.label(text=t[:78], translate=False)

    def execute(self, context):
        d = draft()
        if not (d.title.strip() or text(d)):
            self.report({"WARNING"}, "Écris au moins une phrase")
            return {"CANCELLED"}
        if d.via == "WEB":
            r = bpy.ops.wm.url_open(url=address(d))
            if "FINISHED" in r:
                empty()
            return r
        if not bpy.app.online_access:
            self.report({"WARNING"}, "Blender n'a pas accès à Internet : ton message est gardé dans le panneau")
            return {"CANCELLED"}
        if S["job"]:
            return {"CANCELLED"}
        S["job"] = threading.Thread(target=_post, args=(payload(d),), name="nemo-kit-avis", daemon=True)
        S["job"].start()
        bpy.app.timers.register(_poll, first_interval=.2, persistent=True)
        self.report({"INFO"}, "Envoi de ton avis…")
        return {"FINISHED"}


class AK_OT_record(bpy.types.Operator):
    "Commence, puis arrête l'enregistrement de tes actions, pour montrer comment arriver au problème"
    bl_idname = "nemo_kit.record"
    bl_label = "Enregistrer mes actions"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        if actions.S["on"]:
            actions.stop()
            updates._redraw()
            bpy.app.timers.register(_open, first_interval=.05)
        else:
            draft().kind = "BUG"
            context.window.screen = context.window.screen           # referme le panneau d'avis s'il est ouvert
            actions.start()
            updates._redraw()
        return {"FINISHED"}


def _open():
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
        bpy.ops.nemo_kit.feedback("INVOKE_DEFAULT")


class AK_OT_feedback_list(bpy.types.Operator):
    "Les problèmes et les idées déjà signalés, sur la page GitHub de Nemo Kit"
    bl_idname = "nemo_kit.feedback_list"
    bl_label = "Voir les avis déjà donnés"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        return bpy.ops.wm.url_open(url=PAGE.format(updates.OWNER))


def docs():
    return DOCS.format(updates.OWNER) + ("" if langue.EN else "fr/")


class AK_OT_docs(bpy.types.Operator):
    "Ouvrir l'aide de Nemo Kit dans le navigateur : premiers pas, timeline, effets, expressions, raccourcis"
    bl_idname = "nemo_kit.docs"
    bl_label = "Aide en ligne"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        return bpy.ops.wm.url_open(url=docs())


def button(l):
    """Dans la barre du haut, seulement pendant un enregistrement"""
    if actions.S["on"]:
        r = l.row()
        r.alert = True
        r.operator("nemo_kit.record", text="Arrêter l'enregistrement", icon="SNAP_FACE")


CLASSES = (AK_Feedback, AK_OT_feedback, AK_OT_record, AK_OT_feedback_list, AK_OT_docs)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.ak_feedback = PointerProperty(type=AK_Feedback, options={"SKIP_SAVE"})


def unregister():
    del bpy.types.WindowManager.ak_feedback
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
