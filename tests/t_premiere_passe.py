"""La première lecture allège ses images d'après ce que coûte la compo elle-même, pas celle qu'on lisait avant."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import apercu_garde as AG
D = AG._vie["duree"]; D.clear(); compo(); autre = sc.copy(); n = AG.pleine(sc); k = lambda s: (s.session_uid, n)
ok("rien de mesuré : l'image finie", AG.premiers(sc) == n, AG.premiers(sc)); D[k(sc)] = .1; ok("un peu longue : 4", AG.premiers(sc) == 4, AG.premiers(sc))
D[k(sc)] = .3; ok("lourde : 1", AG.premiers(sc) == 1, AG.premiers(sc)); ok("l'autre compo n'en hérite pas", AG.premiers(autre) == n, AG.premiers(autre)); D[k(autre)] = .01; ok("ni l'inverse", (AG.premiers(sc), AG.premiers(autre)) == (1, n)); D.clear()
