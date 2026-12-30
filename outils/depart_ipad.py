"""Premier départ de Nemo Kit sur iPad : déplie contenu.zip à côté de ce fichier, puis lance le vrai kit.
Certains Blender pour iPad installent un add-on fichier par fichier, très lentement : le kit entier y prenait une minute, l'écran figé. Celui-ci n'en a que trois."""


def _deplie(ici):
    import os
    import zipfile
    contenu, moi = os.path.join(ici, "contenu.zip"), "__init__.py"
    with zipfile.ZipFile(contenu) as z:
        z.extractall(ici, [n for n in z.namelist() if n != moi])
        with open(os.path.join(ici, moi + ".neuf"), "wb") as f:
            f.write(z.read(moi))
    os.replace(os.path.join(ici, moi + ".neuf"), os.path.join(ici, moi))        # en dernier : coupé avant, le prochain départ recommence tout
    os.remove(contenu)


_deplie(__path__[0])
with open(__file__, "rb") as _f:
    exec(compile(_f.read(), __file__, "exec"))
