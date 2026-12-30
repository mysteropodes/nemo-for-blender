"""Un rendu à plusieurs machines : l'atelier, un dossier de travail et le Blender sans fenêtre qui rend dedans. Le même chez celui qui lance le rendu et chez ceux qui prêtent leur ordinateur."""
import os
import subprocess
from . import rendu_fond as fond
from .rendu_fond_fils import ETAT, STOP, TRAVAIL, lit, note
from .rendu_partage_fils import FAITE, SORTIE, ordre


class Atelier:
    def __init__(self, d, t):
        self.d, self.t, self.p, self.k, self.e = d, t, None, 0, {}
        os.makedirs(os.path.join(d, SORTIE), exist_ok=True)

    def lance(self):
        self.p = fond.lance(self.d, "rendu_partage_fils", self.t["pilotes"], not self.t.get("recu"))
        self.t["pid"] = self.p.pid
        note(os.path.join(self.d, TRAVAIL), self.t)

    def lit(self):
        self.e = lit(os.path.join(self.d, ETAT)) or self.e
        return self.e

    def pret(self):
        return bool(self.e.get("pret"))

    def tourne(self):
        """Vrai tant qu'il travaille. Tombé pendant que le moteur 2D dessinait, un autre reprend sans lui, une fois"""
        if self.p is None or self.p.poll() is None:
            return True
        self.lit()
        if not self.e.get("moteur_2d") or self.t.get("sans_2d"):
            return False
        self.t["sans_2d"] = True
        note(os.path.join(self.d, ETAT), {**self.e, "pret": False, "moteur_2d": False})
        self.lance()
        return True

    def demande(self, **o):
        """Un ordre de plus ; ils se font l'un après l'autre → son numéro"""
        self.k += 1
        note(os.path.join(self.d, ordre(self.k)), o)
        return self.k

    def fait(self, k):
        return self.e.get("fait", 0) >= k

    def images(self):
        """Celles qui sont prêtes et que personne n'a prises → [(rang du fichier, numéro d'image, chemin)]"""
        d = os.path.join(self.d, SORTIE)
        return sorted((int(m[2]), int(m[3]), os.path.join(d, f)) for f in os.listdir(d) if (m := FAITE.fullmatch(f)) and m[1] == "ok")

    @staticmethod
    def prise(p):
        """Cette image est partie : il n'en reste que le nom, pour ne pas la refaire"""
        d, f = os.path.split(p)
        with open(os.path.join(d, "pris" + f[2:]), "wb"):
            pass
        os.remove(p)

    def ferme(self):
        if self.p is not None and self.p.poll() is None:
            note(os.path.join(self.d, STOP), 1)
            self.p.terminate()
            try:
                self.p.wait(5)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait(5)
