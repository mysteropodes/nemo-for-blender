"""Export Rive : la compo devient un projet Rive CLI (rive.yaml, scene.rml et ses images), un artboard et une timeline dont les clés restent des clés.
Si la commande « rive » est sur la machine, elle en fait aussi le fichier .riv. Ce qui est relevé image par image, approché ou laissé de côté est dit à la fin."""
import os
import shutil
import subprocess
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import bench, export_svg, machine, pixels
from .export_rive_scene import Scene

MARK, WAIT = "<!-- Nemo Kit -->", 90
HEADS = ("Clés relevées image par image : ", "Approché : ", "Non repris : ")
REFUSED = {3: "Pas de fichier .riv : Rive demande une connexion. Taper « rive login » dans un terminal, puis exporter à nouveau",
           7: "Pas de fichier .riv : Rive est injoignable. Vérifier la connexion à Internet, puis exporter à nouveau",
           8: "Pas de fichier .riv : Rive CLI est trop ancien. Taper « rive update » dans un terminal, puis exporter à nouveau",
           9: "Pas de fichier .riv : le quota du mois est atteint sur ce compte Rive",
           10: "Pas de fichier .riv : choisir l'espace de travail Rive. Taper « rive workspace » dans un terminal, puis exporter à nouveau"}


def tool():
    """La commande « rive », ou None. Lancé d'un clic, Blender ne voit pas toujours les dossiers du terminal"""
    exe = "rive.exe" if machine.WIN else "rive"
    L = [os.path.join(machine.HOME, ".rive", "bin", exe), "/opt/homebrew/bin/rive", "/usr/local/bin/rive", os.path.join(machine.HOME, ".local", "bin", exe)]
    return shutil.which("rive") or next((p for p in L if os.path.isfile(p) and os.access(p, os.X_OK)), None)


def ours(folder):
    """Peut-on écrire dans ce dossier ? Oui s'il est vide, absent, ou s'il vient d'un export d'ici"""
    if not os.path.isdir(folder) or not [f for f in os.listdir(folder) if not f.startswith(".")]:
        return True
    try:
        with open(os.path.join(folder, "scene.rml"), encoding="utf-8") as f:
            return MARK in f.read(4000)
    except (OSError, UnicodeDecodeError):
        return False


def write(folder, name, text, images):
    """Le projet : rive.yaml, scene.rml, et les images à côté"""
    os.makedirs(folder, exist_ok=True)
    head, rest = text.split("\n", 1)
    files = {"rive.yaml": f"name: {name}\n".encode(), "scene.rml": f"{head}\n  {MARK}\n{rest}".encode()} | {f: data for _e, f, data in images.values() if data}
    for f, data in files.items():
        with open(os.path.join(folder, f), "wb") as q:
            q.write(data)
    return sum(map(len, files.values()))


def compile_(folder, name):
    """Le fichier .riv → (chemin, "") ou (None, ce qui l'empêche). C'est le serveur de Rive qui signe le fichier : il faut un compte, et chaque fichier compte dans son quota du mois"""
    exe = tool()
    if not exe:
        return None, "Commande « rive » introuvable : le projet est écrit, sans fichier .riv. Installer Rive CLI, puis exporter à nouveau"
    p = os.path.join(folder, "build", name + ".riv")
    try:
        if os.path.isfile(p):
            os.remove(p)                                 # celui d'un export d'avant ne doit pas passer pour celui-ci
        r = subprocess.run([exe, folder, "--publish=local"], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=WAIT, check=False, **machine.HUSH)
    except (OSError, subprocess.TimeoutExpired):
        return None, "La commande « rive » n'a pas répondu : le projet est écrit, sans fichier .riv"
    if r.returncode == 0 and os.path.isfile(p):
        return p, ""
    if r.returncode in REFUSED:
        return None, REFUSED[r.returncode]
    L = [x.strip() for x in (r.stderr + "\n" + r.stdout).splitlines() if x.strip()]
    why = next((x for x in L if "error" in x.lower()), L[0] if L else "")[:160]
    return None, "Pas de fichier .riv : la commande « rive » a refusé le projet" + (f" ({why})" if why else "")


def told(e):
    """Une phrase claire sur ce qui n'est pas repris tel quel"""
    out = []
    for head, d in zip(HEADS, (e.cooked, e.near, e.lost)):
        L = [f"{k} ({', '.join(sorted(set(v))[:3])}{'…' if len(set(v)) > 3 else ''})" if v else k for k, v in d.items()]
        out += [head + " ; ".join(L)] if L else []
    return ". ".join(out)


def export(context, folder, only=None, back=True, loop=True, exact=False):
    """Écrit le projet dans ce dossier → (export, octets écrits)"""
    name, w = os.path.basename(folder), context.window_manager
    w.progress_begin(0, 100)
    try:
        with Scene(context, only, exact) as e:
            e.back = back
            t = e.build(name, loop, lambda k: w.progress_update(k * 100))
    finally:
        w.progress_end()
    return e, write(folder, name, t, e.images) if e.count else 0


class AK_OT_rive(bench.Op, bpy.types.Operator):
    "Exporter la composition en projet Rive : calques, tracés et clés restent modifiables. Écrit aussi le fichier .riv si la commande « rive » est installée"
    bl_idname = "nemo_kit.rive"
    bl_label = "Exporter en Rive"
    bl_options = {"REGISTER"}
    what: EnumProperty(name="Calques", items=[("ALL", "Tous", "Tous les calques visibles de la composition"), ("PICKED", "Choisis", "Seulement les calques choisis")])
    back: BoolProperty(name="Fond de la composition", description="L'artboard prend la couleur du fond", default=True)
    loop: BoolProperty(name="En boucle", description="La timeline recommence quand elle est finie", default=True)
    exact: BoolProperty(name="Garder les valeurs d'opacité", description="Blender mélange de la lumière, Rive des couleurs d'écran : par défaut, les opacités sont revues pour que l'image reste la même. Ici, 50 % reste 50 %")
    riv: BoolProperty(name="Faire aussi le fichier .riv", description="Avec la commande « rive », si elle est installée et connectée à un compte Rive. Chaque fichier compte comme une publication dans le quota du mois de ce compte", default=True)
    filepath: StringProperty(subtype="FILE_PATH")

    def invoke(self, context, _event):
        self.filepath = os.path.join(os.path.dirname(bpy.data.filepath) or machine.desktop(), bpy.path.clean_name(context.scene.name) + "_rive")
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def draw(self, _context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        l.prop(self, "what")
        c = l.column()
        c.use_property_split = False
        for k in ("back", "loop", "exact", "riv"):
            c.prop(self, k)

    def execute(self, context):
        s = context.scene
        only = export_svg.chosen(context) if self.what == "PICKED" else None
        if only is not None and not only:
            return self.no("Sélectionner d'abord un calque")
        folder = bpy.path.abspath(self.filepath).rstrip("/\\")
        folder = os.path.join(os.path.dirname(folder), bpy.path.clean_name(os.path.splitext(os.path.basename(folder))[0]) or "rive")
        if not ours(folder):
            return self.no("Ce dossier contient déjà autre chose : choisir un autre nom")
        try:
            e, size = export(context, folder, only, self.back, self.loop, self.exact)
        except OSError as x:
            return self.no(f"Impossible d'écrire le projet : {x.strerror}")
        if not e.count:
            return self.no("Rien à exporter : aucun calque visible")
        riv, why = compile_(folder, os.path.basename(folder)) if self.riv else (None, "")
        head = f"{os.path.basename(folder)} · {e.count} calques, {e.keys} clés, {pixels.poids(size)}" + (" · fichier .riv dans « build »" if riv else "")
        s["ak_web_dit"] = ". ".join(q for q in (head, why, told(e)) if q)
        self.report({"WARNING"} if e.lost or why else {"INFO"}, s["ak_web_dit"])
        bench.redraw()
        return {"FINISHED"}


def entry(self, _context):
    self.layout.operator("nemo_kit.rive", text="Rive, projet animé…")


def register():
    bpy.utils.register_class(AK_OT_rive)
    export_svg.AK_MT_export.append(entry)


def unregister():
    export_svg.AK_MT_export.remove(entry)
    bpy.utils.unregister_class(AK_OT_rive)
