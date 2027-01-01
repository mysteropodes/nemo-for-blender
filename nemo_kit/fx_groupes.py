"""Les effets à beaucoup de réglages les rangent par groupes, qu'on replie dans le volet comme dans la timeline"""
from . import boite_table, cloneur_table, fract_table, fx_feu_table, fx_grains_table, souligne_table

TABLES = {t.KIND: t for t in (fx_grains_table, boite_table, cloneur_table, souligne_table, fx_feu_table, *fract_table.TABLES)}
GROUPS = {k: t.GROUPS for k, t in TABLES.items()}       # sorte d'effet → ses groupes
WHERE = {(k, q[0]): g[0] for k, G in GROUPS.items() for g in G for q in g[3]}      # (sorte, réglage) → son groupe
NAMES = {g[0]: g[1] for G in GROUPS.values() for g in G}
SHUT = {g[0] for G in GROUPS.values() for g in G if not g[2]} | {"cours"}      # repliés tant qu'on ne les ouvre pas ; « cours » : les courbes de la vie d'un grain
assert len(NAMES) == sum(map(len, GROUPS.values()))     # une clé de groupe ne sert qu'à un effet


def mark(i, g):
    """Ce qu'on retient d'un groupe qui n'est pas comme au départ : « GP3:emet » replié, « GO3:phys » ouvert"""
    return f"{'GO' if g in SHUT else 'GP'}{i}:{g}"


def folded(kept, i, g):
    return (mark(i, g) in kept) != (g in SHUT)


def opens(paths, kinds):
    """kinds : {numéro : sorte}. → (à oublier, à retenir) pour que ces réglages se voient. Tout l'effet demandé d'un coup : ses groupes restent comme ils sont"""
    mine = {}
    for p in paths:
        i, _, k = p[4:-2].partition("_") if p.startswith('["fx') else ("", "", "")
        g = WHERE.get((kinds.get(i), k))
        if g:
            mine.setdefault(i, []).append(g)
    L = {(i, g) for i, G in mine.items() if len(G) < 20 for g in G}
    return {mark(i, g) for i, g in L if g not in SHUT}, {mark(i, g) for i, g in L if g in SHUT}
