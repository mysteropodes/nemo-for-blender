"""Les petits fichiers de réglages du kit : lire, et garder"""
import copy
import json
import os
import bpy
from . import anciens_mots, rangement


def store(name, default):
    p = os.path.join(rangement.dossier(), name)
    try:
        with open(p, encoding="utf-8") as f:
            return p, json.loads(anciens_mots.words(f.read()))      # un bouton d'avant la 0.7 cite d'anciennes commandes
    except (OSError, ValueError):
        return p, default


def keep(name, data):
    p, _d = store(name, None)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


class Choix:
    """De petits choix retenus d'une fois sur l'autre. start : ce qu'ils valent au premier lancement, qui dit aussi leur genre"""

    def __init__(self, name, start, clean=None):
        self.name, self.start, self.clean, self.now = name, start, clean, None

    def all(self):
        if self.now is None:
            d = store(self.name, {})[1]
            self.now = {k: d[k] if isinstance(d, dict) and isinstance(d.get(k), type(v)) else copy.copy(v) for k, v in self.start.items()}
            if self.clean:
                self.clean(self.now)
        return self.now

    def put(self, key, v):
        d = self.all()
        if d[key] != v:
            d[key] = v
            keep(self.name, d)

    def turn(self, key, x):
        """Dans la liste, ou plus"""
        L = self.all()[key]
        self.put(key, [k for k in L if k != x] if x in L else [*L, x])

    def first(self, key, x, last=12):
        """En tête de liste, sans s'y répéter"""
        L = self.all()[key]
        if L[:1] != [x]:
            self.put(key, [x, *(k for k in L if k != x)][:last])

    def forget(self):
        self.now = None
