"""Pour les essais : donne sous leur nom court les modules du moteur, qui vivent dans le kit installé (nemo_kit/)."""
import importlib
import sys
import bpy

KIT = next(k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "nemo_kit")
COURTS = {"moteur": "moteur_2d", "refus": "refus_2d", "recettes": "recettes_2d", "noeuds": "noeuds_2d", "noeuds_ecran": "noeuds_ecran_2d", "montre": "apercu_envoi"}
for nom in ("moteur", "refus", "lit_compo", "lit_formes", "lit_instants", "lit_lettres", "lit_masques", "place_3d", "tranches_3d", "couleurs_vue", "montre"):
    sys.modules[nom] = importlib.import_module(f"{KIT}.{COURTS.get(nom, nom)}")
