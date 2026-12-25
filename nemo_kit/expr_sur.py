"""Garde-fou des expressions calculées en Python : un pilote natif garde son expression dans le fichier .blend, et Nemo
la relit pour donner la valeur à une autre image que celle affichée. Nemo n'y écrit que des nombres, des noms connus et ses
fonctions ; mais un fichier reçu d'ailleurs pourrait en glisser une autre, et un eval nu y lirait du code. Ce filtre ne laisse
passer que les opérations attendues (calculs, comparaisons, un choix « si… sinon », appels aux fonctions fournies) et refuse
le reste — accès à un attribut, indexation, nom inconnu — avant tout calcul. Rien de ce que Nemo produit n'en est gêné."""
import ast

OPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow, ast.USub, ast.UAdd,
       ast.And, ast.Or, ast.Not, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq)
_vus = {}                                               # expression → (code vérifié, noms employés), False si refusée, None si mal écrite
_NEUF = object()                                         # pas encore vue


# L'expression emploie autre chose que l'autorisé : on ne la calcule pas
class Refuse(Exception):
    pass


def _nombre(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _scan(node, noms):
    """Vrai si tout l'arbre n'emploie que l'autorisé ; ramasse au passage les noms employés dans noms"""
    if isinstance(node, ast.Constant):
        return _nombre(node.value)
    if isinstance(node, ast.Name):
        if not (isinstance(node.ctx, ast.Load) and not node.id.startswith("__")):
            return False
        noms.add(node.id)
        return True
    if isinstance(node, ast.BinOp):
        return isinstance(node.op, OPS) and _scan(node.left, noms) and _scan(node.right, noms)
    if isinstance(node, ast.UnaryOp):
        return isinstance(node.op, OPS) and _scan(node.operand, noms)
    if isinstance(node, ast.BoolOp):
        return isinstance(node.op, OPS) and all(_scan(v, noms) for v in node.values)
    if isinstance(node, ast.Compare):
        return all(isinstance(o, OPS) for o in node.ops) and _scan(node.left, noms) and all(_scan(c, noms) for c in node.comparators)
    if isinstance(node, ast.IfExp):
        return _scan(node.test, noms) and _scan(node.body, noms) and _scan(node.orelse, noms)
    if isinstance(node, ast.Call):                      # seulement un appel à une fonction fournie, sans attribut, sans mot-clé, sans étoile
        return (isinstance(node.func, ast.Name) and _scan(node.func, noms) and not node.keywords
                and all(_scan(a, noms) and not isinstance(a, ast.Starred) for a in node.args))
    return False


def _prep(expr):
    """(code vérifié, noms employés) de l'expression ; False si elle emploie autre chose, None si elle est mal écrite. Gardé d'un appel à l'autre."""
    got = _vus.get(expr, _NEUF)
    if got is _NEUF:
        try:
            arbre = ast.parse(expr, mode="eval")
            employes = set()
            got = (compile(arbre, "<nemo>", "eval"), employes) if _scan(arbre.body, employes) else False
        except SyntaxError:
            got = None
        if len(_vus) > 4000:
            _vus.clear()
        _vus[expr] = got
    return got


def valeur(expr, noms):
    """Le résultat de l'expression, si elle n'emploie que l'autorisé et des noms fournis. Lève Refuse ou SyntaxError sinon, une erreur de calcul au besoin."""
    got = _prep(expr)
    if got is None:
        raise SyntaxError(expr)
    if got is False or not all(n in noms for n in got[1]):
        raise Refuse(expr)
    return eval(got[0], {"__builtins__": {}}, noms)
