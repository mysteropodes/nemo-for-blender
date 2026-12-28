"""Refait nemo_kit/polices_google.txt, la liste des polices de Google Fonts que propose le volet Texte. À lancer de temps en temps : Google en ajoute une par semaine environ.
python3 outils/polices_google.py <font-data.json> <api-response.json>
  font-data.json     : paquet npm « next », dist/compiled/@next/font/dist/google/ (noms, graisses, italiques ; suit Google de près)
  api-response.json  : paquet npm « google-font-metadata », data/ (familles : avec ou sans empattements, manuscrite… ; graisses exactes de chaque italique)
Chaque police absente du second est demandée à Google : celles qu'il ne sert pas encore sont laissées de côté.
Une ligne : nom|genre|graisses droites|graisses italiques. Genre : s sans empattements, e à empattements, t titre, m manuscrite, c chasse fixe, vide si inconnu. Graisse 7 : 700."""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

SORTIE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nemo_kit", "polices_google.txt")
GENRES = {"sans-serif": "s", "serif": "e", "display": "t", "handwriting": "m", "monospace": "c"}
SANS = re.compile(r"^Material (Icons|Symbols)|Barcode|^Libre Barcode|Emoji")       # des dessins, pas des lettres


def servie(nom, graisse, penche):
    """Google donne-t-il vraiment cette police ?"""
    u = "https://fonts.googleapis.com/css2?family=" + urllib.parse.quote_plus(nom) + (":ital,wght@1," if penche else ":wght@") + graisse + "00"
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Nemo-Kit"}), timeout=20) as r:
            return b".ttf" in r.read()
    except urllib.error.HTTPError:
        return False


def main(donnees, reponse):
    with open(donnees, encoding="utf-8") as f:
        D = json.load(f)
    with open(reponse, encoding="utf-8") as f:
        R = {q["family"]: q for q in json.load(f)}
    L = []
    for nom in sorted(set(D) | set(R), key=str.lower):
        if SANS.search(nom):
            continue
        r, d = R.get(nom), D.get(nom)
        if r:
            V = ["400italic" if v == "italic" else v.replace("regular", "400") for v in r["variants"]]
            droites, italiques = (sorted({v[0] for v in V if v.endswith("italic") == p and len(v.removesuffix("italic")) == 3}) for p in (False, True))
        else:
            G = sorted({w[0] for w in d["weights"] if len(w) == 3}) or ["4"]
            droites, italiques = (G if s in d["styles"] else [] for s in ("normal", "italic"))
        if (not r or not d) and not servie(nom, (droites or italiques)[0], not droites):
            print("pas encore servie :", nom)
            continue
        L.append("|".join((nom, GENRES[r["category"]] if r else "", "".join(droites), "".join(italiques))))
    with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    print(len(L), "polices")


main(*sys.argv[1:3])
