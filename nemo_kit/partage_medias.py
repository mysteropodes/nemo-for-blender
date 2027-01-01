"""Travailler à plusieurs : les images, vidéos, sons et polices que cite le projet. Chacun a un numéro ; celui qui ne l'a pas le demande, et ne reçoit que des fichiers annoncés, rangés dans le dossier du partage.
Dans ce qui voyage, un chemin n'est jamais celui du disque d'où il vient : « //Médias/numéro/nom »."""
import hashlib
import os
import re
import shutil
import bpy
from . import partage_sur, projet_lu as P, sound
from .projet_liens import elsewhere, elsewhere as en_voyage, sequence
from .partage_fil import FICHIER
from .pixels import relit

DOSSIER = "Médias"
VOYAGE = re.compile(r"[/\\]" + DOSSIER + r"[/\\]([0-9a-f]{16})[/\\]([^/\\]+)$")
IMAGES = 20000                                          # fichiers au plus pour une séquence


class tout_en_voyage(elsewhere):                            # les chemins de voyage, le temps d'enregistrer ; et rien de cette machine ailleurs : ni la sortie des rendus, ni l'origine des textes
    def __enter__(self):
        super().__enter__()
        L = [(x, k, getattr(x, k)) for x, k, _v in self.was if isinstance(x, bpy.types.Sound) and k == "filepath"]
        L += [(s.render, "filepath", "") for s in bpy.data.scenes if s.library is None] + [(t, "filepath", "") for t in bpy.data.texts if t.library is None]
        for i in bpy.data.images:
            if i.library is None and i.filepath_raw:    # rangée dans le projet, son ancien chemin n'est qu'un souvenir : il ne part pas
                L.append((i, "filepath_raw", "//" + re.split(r"[/\\]", i.filepath_raw)[-1] if i.packed_file and not VOYAGE.search(i.filepath_raw) else i.filepath_raw))
        for x, k, v in L:
            if getattr(x, k):
                self.was.append((x, k, getattr(x, k)))
                setattr(x, k, " " * 1023)               # Blender enregistre la case entière : sans cela, la fin de l'ancien chemin y reste
                setattr(x, k, v)


class Lecture:
    def __init__(self, p):
        """Un fichier lu par morceaux, au moment où ils partent. S'il est réécrit entre-temps, OSError : l'autre saura qu'il ne l'a pas"""
        q = os.stat(p)
        self.p, self.t, self.date = p, q.st_size, q.st_mtime_ns

    def __len__(self):
        return self.t

    def __getitem__(self, k):
        with open(self.p, "rb") as f:                   # rouvert à chaque morceau : un logiciel qui veut le réécrire le peut
            f.seek(k.start)
            b, q = f.read(min(k.stop, self.t) - k.start), os.fstat(f.fileno())
        if (q.st_size, q.st_mtime_ns) != (self.t, self.date) or len(b) != min(k.stop, self.t) - k.start:
            raise OSError("fichier changé pendant l'envoi")
        return b


class Medias:
    def __init__(self, base):
        self.base, self.dossier = base, os.path.join(base, DOSSIER)
        self.fichiers, self.fiches, self.ids, self.lointains = {}, {}, {}, set()        # {numéro: {nom: chemin}}, {numéro: ce qu'on en dit}, {(chemin, taille, date): numéro}, polices citées par un autre, là où elles sont chez lui
        self.trop = []                                  # ceux qui ne viendront pas : introuvables chez l'autre, ou trop gros
        os.makedirs(self.dossier, exist_ok=True)

    # ------------------------------------------------------------ ce qu'on a
    def numero(self, chemin):
        m = VOYAGE.search(chemin)
        if m and os.path.normpath(chemin).startswith(os.path.normpath(self.dossier) + os.sep):
            return m[1]
        st = os.stat(chemin) if os.path.isfile(chemin) else None        # un fichier introuvable voyage sous son numéro lui aussi : il retrouvera son chemin au retour
        k = (chemin, st.st_size, st.st_mtime_ns) if st else (chemin, 0, 0)
        if k not in self.ids:
            self.ids[k] = hashlib.sha256(repr((os.path.basename(chemin), k[1:] if st else chemin, self.base)).encode()).hexdigest()[:16]
        return self.ids[k]

    def liste(self, connus=()):
        """Les médias du projet ouvert → (fiches à annoncer, {chemin: chemin de voyage}). connus : numéros déjà annoncés, qu'on ne redit pas"""
        out, chemins = [], {}
        ranges = {P.full(i.filepath, i.library) for i in bpy.data.images if i.packed_file}       # déjà dans le projet
        L = [(x.path, x.kind) for x in P.media() if x.path not in ranges] + [(P.full(f.filepath, f.library), "POLICE") for f in bpy.data.fonts if f.filepath.lower().endswith(partage_sur.POLICES) and not f.packed_file and f.filepath not in self.lointains]
        for p, sorte in L:
            try:
                partage_sur.nom_sur(os.path.basename(p))
            except partage_sur.Refuse:
                continue
            i = self.numero(p)
            chemins[p] = f"//{DOSSIER}/{i}/{partage_sur.nom_sur(os.path.basename(p))}"
            if i not in self.fiches:
                F = sequence(p)[:IMAGES] if sorte == "SEQUENCE" and os.path.isdir(os.path.dirname(p)) else [p]       # un disque débranché
                self.fichiers[i] = {partage_sur.nom_sur(os.path.basename(f)): f for f in F or [p]}
                self.fiches[i] = {"id": i, "noms": list(self.fichiers[i]), "poids": sum(os.path.getsize(f) for f in self.fichiers[i].values() if os.path.isfile(f)), "sans": [n for n, f in self.fichiers[i].items() if not self._part(f)]}
            if i not in connus:
                out.append(self.fiches[i])
        return out, chemins

    @staticmethod
    def _part(p):
        """Ce fichier peut-il partir ? Il est là, et pas trop gros pour la liaison"""
        return os.path.isfile(p) and os.path.getsize(p) <= FICHIER

    def ouvre(self, i, nom):
        """Les octets d'un fichier annoncé, lus au fur et à mesure de l'envoi. None s'il n'est pas (encore) ici"""
        p = self.fichiers.get(i, {}).get(nom)
        if p is None or not self._part(p):
            return None
        return Lecture(p)

    # ------------------------------------------------------------ ce qu'on reçoit
    def annonce(self, L):
        """Ce que l'autre a → [(numéro, nom)] qui manquent ici"""
        out = []
        for q in L[:5000]:
            i, noms = q["id"], [partage_sur.nom_sur(n) for n in q["noms"][:IMAGES]]
            if not re.fullmatch(r"[0-9a-f]{16}", i):
                raise partage_sur.Refuse("numéro de média refusé")
            if i in self.fiches:
                continue
            self.fiches[i] = {"id": i, "noms": noms, "poids": int(q["poids"])}
            self.fichiers[i] = {n: os.path.join(self.dossier, i, n) for n in noms}
            sans = set(map(str, q.get("sans", ())))
            self.trop += [n for n in noms if n in sans]
            out += [(i, n) for n in noms if n not in sans and not os.path.isfile(self.fichiers[i][n])]
        return out

    def garde(self, i, nom, b):
        """Range un fichier demandé. Vrai si ce média est complet"""
        p = self.fichiers[i][nom]
        if not os.path.normpath(p).startswith(os.path.normpath(self.dossier) + os.sep):
            raise partage_sur.Refuse("fichier non demandé")
        if shutil.disk_usage(self.dossier).free < len(b) + 2 ** 28:
            raise OSError("plus de place sur le disque")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".part", "wb") as f:
            f.write(b)
        os.replace(p + ".part", p)
        return all(os.path.isfile(q) for q in self.fichiers[i].values())

    def _ici(self, v):
        m = VOYAGE.search(v) if isinstance(v, str) else None
        return self.fichiers.get(m[1], {}).get(m[2]) or os.path.join(self.dossier, m[1], m[2]) if m else None

    def permis(self, v):
        """Ce chemin est-il celui d'un média du partage ?"""
        p = os.path.normpath(bpy.path.abspath(v))
        return p.startswith(os.path.normpath(self.dossier) + os.sep) or any(p == q for F in self.fichiers.values() for q in F.values())

    def pose(self, L):
        """Les chemins de voyage deviennent ceux du dossier de ce partage"""
        for x in L:
            if isinstance(x, (bpy.types.Image, bpy.types.Sound)):
                p = self._ici(x.filepath)
                if p and isinstance(x, bpy.types.Image):
                    x.filepath_raw = p
                elif p and x.filepath != p:
                    x.filepath = p
            elif isinstance(x, bpy.types.Object) and self._ici(x.get("ak_son")):
                x["ak_son"] = self._ici(x["ak_son"])
            elif isinstance(x, bpy.types.Scene) and x.sequence_editor:
                for q in x.sequence_editor.strips_all:
                    if self._ici(q.get("ak_de")):
                        q["ak_de"] = self._ici(q["ak_de"])

    def attendue(self, chemin):
        """Le chemin d'une police ne peut pas être réécrit : elle arrive avec celui de l'autre machine. Est-ce une de celles qu'il a annoncées ?"""
        nom = re.split(r"[/\\]", chemin)[-1]
        if any(nom in F for F in self.fichiers.values()):
            self.lointains.add(chemin)
            return True
        return False

    def polices(self):
        """Blender ne laisse pas changer le fichier d'une police : celle qui manque ici est remplacée par la même, lue dans le dossier du partage"""
        for x in list(bpy.data.fonts):
            if x.packed_file or not x.filepath or x.filepath == "<builtin>" or x.filepath not in self.lointains and os.path.isfile(P.full(x.filepath, x.library)):
                continue
            nom = re.split(r"[/\\\\]", x.filepath)[-1]
            p = next((F[nom] for F in self.fichiers.values() if nom in F and os.path.isfile(F[nom])), None)
            if p:
                q = bpy.data.fonts.load(p, check_existing=True)
                x.user_remap(q)
                bpy.data.fonts.remove(x)

    def polices_d_ici(self):
        """Une police annoncée mais jamais venue ne se lit pas ailleurs sur cette machine : Blender met la sienne, comme chez celui à qui elle manque"""
        for x in list(bpy.data.fonts):
            if x.filepath in self.lointains and not x.packed_file:
                x.user_remap(bpy.data.fonts.load("<builtin>", check_existing=True))
                bpy.data.fonts.remove(x)

    def arrive(self, i):
        """Ce média est là : les calques qui l'attendaient le montrent"""
        d = os.path.join(self.dossier, i) + os.sep
        for x in bpy.data.images:
            if P.full(x.filepath, x.library).startswith(d):
                relit(x)
        self.polices()
        for s in bpy.data.scenes:
            if s.get("ak_compo") and any(str(o.get("ak_son", "")).startswith(d) for o in s.objects if o):
                sound.settle(s)
        P.stale()

