"""Les liens du projet vers ses fichiers : retrouver ceux qui manquent, rassembler tout dans un dossier, retirer ce qui ne sert pas"""
import os
import shutil
import time
import bpy
from . import donnees, legeres, projet_lu as P, sound
from .pixels import relit

LIMIT = 20.0                                            # secondes : un disque entier choisi par erreur ne bloque pas Blender plus longtemps


def point(x, path):
    """Le même élément, lu à un autre endroit du disque"""
    old = x.path
    for o in bpy.data.objects:
        if o.get("ak_son") and P.full(o["ak_son"]) == old:
            o["ak_son"] = path
    for i in x.ids:
        if isinstance(i, bpy.types.Text):
            donnees.pointe(i, path)
        elif i.library is None and isinstance(i, (bpy.types.Image, bpy.types.Sound)):
            if isinstance(i, bpy.types.Image):
                legeres.rend(i)
            i.filepath = path
            if isinstance(i, bpy.types.Image):
                relit(i)
    for s in bpy.data.scenes:
        if s.sequence_editor and s.get("ak_compo"):
            sound.settle(s)
    P.stale()


def alike(a, b):
    """Combien de dossiers en commun, en partant de la fin : …/tournage/plan 3/a.mov est plus proche de …/plan 3/a.mov"""
    n = 0
    for u, v in zip(reversed(a.casefold().split(os.sep)), reversed(b.casefold().split(os.sep))):
        if u != v:
            break
        n += 1
    return n


def search(folder, names):
    """{nom en minuscules: [chemins]} de ces fichiers, dans ce dossier et tous ceux qu'il contient → (trouvés, arrêté faute de temps)"""
    out, end = {}, time.monotonic() + LIMIT
    for base, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            if f.casefold() in names:
                out.setdefault(f.casefold(), []).append(os.path.normpath(os.path.join(base, f)))
        if time.monotonic() > end:
            return out, True
    return out, False


def recover(folder):
    """Cherche dans ce dossier tous les fichiers introuvables → (retrouvés, encore introuvables, arrêté faute de temps)"""
    _uses, lost = P.known(True)
    L = [x for x in P.media() if x.key in lost]
    found, short = search(folder, {x.name.casefold() for x in L})
    n = 0
    for x in L:
        C = found.get(x.name.casefold())
        if C:
            point(x, max(C, key=lambda p: alike(p, x.path)))
            n += 1
    return n, len(L) - n, short


# ---------------------------------------------------------------- remplacer
def replace(x, path):
    """Un autre fichier partout où celui-ci sert : chaque calque garde sa place, ses clés et ses effets → (calques changés, ce qui n'a pas marché)"""
    from .footage import swap
    if x.kind == "DATA":
        try:
            point(x, path)
        except (ValueError, OSError) as e:
            return 0, str(e)
        return 1, ""
    uses, _lost = P.known(True)
    n, said, home, label = 0, "", x.home, x.label if x.chosen_label else None
    for s, o in uses.get(x.key, ()):
        o, s = bpy.data.objects.get(o), bpy.data.scenes.get(s)
        if o is None or s is None:
            continue
        bad = swap(o, path, s)
        if isinstance(bad, str) and bad:
            said = bad
        else:
            n += 1
    P.stale()
    q = P.find("M:" + P.full(path))
    if q is not None and n:
        from .projet_range import put, tag
        if not q.home:
            put(q, home)
        if label is not None:
            tag(q, label)
    return n, said


# ---------------------------------------------------------------- retirer
def remove(x):
    """Retire un média que rien n'utilise"""
    for i in x.ids:
        if isinstance(i, bpy.types.Image):
            bpy.data.images.remove(i)
        elif isinstance(i, bpy.types.Sound):
            bpy.data.sounds.remove(i)
        elif isinstance(i, bpy.types.Text):
            bpy.data.texts.remove(i)


def leftovers():
    return [x for x in P.media() if P.idle(x) and any(isinstance(i, (bpy.types.Image, bpy.types.Sound, bpy.types.Text)) and i.library is None for i in x.ids)]


# ---------------------------------------------------------------- rassembler
def sequence(path):
    """Tous les fichiers d'une séquence numérotée"""
    base, ext = os.path.splitext(os.path.basename(path))
    stem, d = base.rstrip("0123456789"), os.path.dirname(path)
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.startswith(stem) and f.endswith(ext) and f[len(stem):-len(ext) or None].isdigit()]


def shelves():
    """{id: chemin} : les dossiers du projet, comme sur un disque"""
    F = {d["id"]: d for d in P.folders()}
    clean = lambda t: "".join("_" if c in '\\/:*?"<>|' else c for c in t).strip(" .") or "_"

    def walk(u, seen=()):
        d = F.get(u)
        return "" if d is None or u in seen else os.path.join(walk(d["dans"], (*seen, u)), clean(d["nom"]))
    return {u: walk(u) for u in F}


def collect(folder, used_only=True):
    """Copie le projet et tous ses fichiers dans ce dossier. Le projet ouvert n'est pas touché → (projet copié, fichiers copiés, introuvables)"""
    _uses, lost = P.known(True)
    where, moved, taken, done, missing = shelves(), {}, set(), {}, 0
    for x in P.media(True):
        if x.key in lost:
            missing += 1
            continue
        if used_only and P.idle(x) or not os.path.exists(x.path):       # rangé dans le .blend : il voyage avec
            continue
        files = sequence(x.path) if x.kind == "SEQUENCE" else [x.path]
        same = tuple(files)
        if same in done:                                # la même suite, prise par une autre de ses images : ses fichiers sont déjà copiés
            moved[x.path] = "//" + os.path.join(done[same], x.name).replace(os.sep, "/")
            continue
        d = os.path.join("Médias", where.get(x.home, ""))
        if P.fabrique(x):                               # une suite du kit : toutes ont les mêmes noms de fichiers, chacune garde donc son dossier
            d, i = os.path.join(d, os.path.basename(os.path.dirname(x.path))), 2
            while d.casefold() in taken:
                d, i = f"{d} {i}", i + 1
            taken.add(d.casefold())
        if len(files) > 1:                              # deux suites qui commencent toutes deux à 0001 : la seconde a son dossier, sinon elle écrase les images de la première
            own, i = d, 1
            while any(os.path.join(d, os.path.basename(f)).casefold() in taken for f in files):
                d, i = os.path.join(own, os.path.basename(os.path.dirname(x.path)) or "Suite") + (f" {i}" if i > 1 else ""), i + 1
            taken |= {os.path.join(d, os.path.basename(f)).casefold() for f in files}
        stem, ext = os.path.splitext(x.name)
        to, i = os.path.join(d, x.name), 2
        while len(files) < 2 and to.casefold() in taken:
            to, i = os.path.join(d, f"{stem} {i}{ext}"), i + 1
        taken.add(to.casefold())
        if len(files) > 1:
            done[same] = d
        os.makedirs(os.path.join(folder, d), exist_ok=True)
        for f in files:
            shutil.copy2(f, os.path.join(folder, d, os.path.basename(f)) if len(files) > 1 else os.path.join(folder, to))
        moved[x.path] = "//" + to.replace(os.sep, "/")
    out = os.path.join(folder, os.path.basename(bpy.data.filepath) or "Projet.blend")
    with elsewhere(moved):
        bpy.ops.wm.save_as_mainfile(filepath=out, copy=True, relative_remap=False, check_existing=False)
    return out, len(moved), missing


COPY = []                                               # une copie du projet s'enregistre avec les chemins de son nouveau dossier


class elsewhere:
    """Le temps d'enregistrer la copie, les chemins sont ceux du nouveau dossier. Tout revient après, même si l'enregistrement échoue"""

    def __init__(self, moved):
        self.moved, self.was = moved, []

    def __enter__(self):
        legeres.vraies()                                # les chemins à changer sont ceux des vraies vidéos
        COPY.append(self)
        legeres.ATTEND.append(self)
        for i in bpy.data.images:
            to = self.moved.get(P.full(i.filepath, i.library)) if i.filepath and i.library is None else None
            if to:
                self.was.append((i, "filepath_raw", i.filepath_raw))
                i.filepath_raw = to
        for s in bpy.data.sounds:
            to = self.moved.get(P.full(s.filepath)) if s.filepath and s.library is None else None
            if to:
                self.was.append((s, "filepath", s.filepath))
                s.filepath = to
        for t in donnees.tous():
            to = self.moved.get(donnees.chemin(t))
            if to:
                self.was.append((t, donnees.CLE, t[donnees.CLE]))
                t[donnees.CLE] = to
        for x in [o for o in bpy.data.objects if o.get("ak_son")] + [q for s in bpy.data.scenes if s.sequence_editor for q in s.sequence_editor.strips_all if q.get("ak_de")]:
            k = "ak_son" if isinstance(x, bpy.types.Object) else "ak_de"
            to = self.moved.get(P.full(x[k]))
            if to:
                self.was.append((x, k, x[k]))
                x[k] = to

    def __exit__(self, *_a):
        COPY.remove(self)
        for x, k, v in reversed(self.was):
            if k in {"ak_son", "ak_de", donnees.CLE}:
                x[k] = v
            else:
                setattr(x, k, v)
        legeres.ATTEND.remove(self)
        legeres.accorde()
        return False
