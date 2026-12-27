"""Garde-fou des expressions calculées en Python : un pilote natif garde son expression dans le fichier .blend, et Nemo
la relit pour donner la valeur à une autre image que celle affichée. Nemo n'y écrit que des nombres, des noms connus et ses
fonctions ; mais un fichier reçu d'ailleurs pourrait en glisser une autre, et un eval nu y lirait du code. Ce filtre ne laisse
passer que les opérations attendues (calculs, comparaisons, un choix « si… sinon », appels aux fonctions fournies) et refuse
le reste — accès à un attribut, indexation, nom inconnu — avant tout calcul. Rien de ce que Nemo produit n'en est gêné.
Un calcul permis peut aussi tout figer : 9**9**9 ou factorial(10**6) font des nombres entiers de millions de chiffres. Les
puissances et ces fonctions passent donc par des gardes qui refusent un résultat plus grand que tout nombre à virgule."""
import ast
import math

OPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow, ast.USub, ast.UAdd,
       ast.And, ast.Or, ast.Not, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq)
_vus = {}                                               # expression → (code vérifié, noms employés), False si refusée, None si mal écrite
_NEUF = object()                                         # pas encore vue


# L'expression emploie autre chose que l'autorisé : on ne la calcule pas
class Refuse(Exception):
    pass


def _nombre(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _entier(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _puissance(a, b, m=None):
    """a ** b, ou pow(a, b, m) ; refuse un entier plus grand que tout nombre à virgule, qui prendrait des minutes à calculer"""
    if m is None and _entier(a) and _entier(b) and b > 0 and abs(a) > 1 and b * math.log2(abs(a)) > 1100:
        raise OverflowError("puissance trop grande")
    return a ** b if m is None else pow(a, b, m)


def _factorielle(n):
    if _entier(n) and n > 170:                         # factorial(171) ne tient déjà plus dans un nombre à virgule
        raise OverflowError("factorielle trop grande")
    return math.factorial(n)


def _choix(n, k, ordre):
    """comb(n, k), ou perm(n, k) si ordre ; refuse un résultat plus grand que tout nombre à virgule"""
    if _entier(n) and _entier(k) and 0 <= k <= n:
        if min(k, n - k) > 5000:                        # au moins 2**5000 : trop grand sans même l'estimer
            raise OverflowError("choix trop grand")
        taille = math.lgamma(n + 1) - math.lgamma(n - k + 1) - (0 if ordre else math.lgamma(k + 1))
        if taille > 760:
            raise OverflowError("choix trop grand")
    return math.perm(n, k) if ordre else math.comb(n, k)


# les gardes, rangées hors de portée de l'expression (un nom en double tiret-bas y est refusé)
GARDES = {"__g_puissance": _puissance, "__g_factorial": _factorielle,
          "__g_comb": lambda n, k: _choix(n, k, False), "__g_perm": lambda n, k=None: _factorielle(n) if k is None else _choix(n, k, True)}
_GLOBAUX = {"__builtins__": {}, **GARDES}
_GARDEES = {"pow": "__g_puissance", "factorial": "__g_factorial", "comb": "__g_comb", "perm": "__g_perm"}


# Fait passer chaque puissance et chaque appel à pow, factorial, comb ou perm par sa garde
class _Garde(ast.NodeTransformer):
    def visit_BinOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Pow):
            return ast.copy_location(ast.Call(ast.Name("__g_puissance", ast.Load()), [node.left, node.right], []), node)
        return node

    def visit_Call(self, node):
        self.generic_visit(node)
        if node.func.id in _GARDEES:                    # le nom reste exigé parmi les noms fournis ; seule la garde est appelée
            node.func = ast.copy_location(ast.Name(_GARDEES[node.func.id], ast.Load()), node.func)
        return node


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
            ok = _scan(arbre.body, employes)
            got = (compile(ast.fix_missing_locations(_Garde().visit(arbre)), "<nemo>", "eval"), employes) if ok else False
        except SyntaxError:
            got = None
        except (RecursionError, MemoryError, ValueError):     # une somme de milliers de termes, un caractère nul
            got = False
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
    return eval(got[0], _GLOBAUX, noms)
