"""Pour les essais du partage qui ne parlent pas de la porte : l'option est allumée, et l'hôte laisse entrer tout le monde, comme s'il cliquait. t_partage_porte.py essaie la porte elle-même"""
from bl_ext.user_default.nemo_kit import partage_entree, remarques_ui
remarques_ui.prefs().partage = True
_vrai = partage_entree.frappe
def _frappe(s, n, *a):
    _vrai(s, n, *a); partage_entree.accepte(s, n)
partage_entree.frappe = _frappe
