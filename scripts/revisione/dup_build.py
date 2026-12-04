import sys
sys.path.insert(0, "/home/user/MTGA-draft-support/tests")
import numpy as np
from test_build import card, book
from draftbot.engine.build import Builder
from draftbot.engine.deckmodel import DECK_SLOTS, DeckModel

m = DeckModel("premier", 0.2, {"mean_q": 1.5, "top3": 1.4, "arch": 0.0, "n_le2": 0.01, "n_ge5": 0.0,
                               "lands": -0.009, "splash": -0.03, "extra_colors": -0.035},
              0.95, list(np.linspace(0.06, -0.01, DECK_SLOTS)), 0.55, ["X"], 0, None, "x")
# 22 magie W da 5 mana, poi due copie della stessa carta da 2 mana appena sotto in qualita'
pool = [card(f"Big{i}", 0.02, "W", mv=5) for i in range(11)] + [card(f"UBig{i}", 0.02, "U", mv=5) for i in range(11)]
dup = card("Dup", 0.015, "U", mv=2)
pool += [dup, dup] + [card("Junk", -0.05, "U", mv=3)]
bk = book(pool)
b = Builder(bk, m).best_builds(pool, k=1)[0]
names = [c.name for c in b.spells]
print("main", b.main, "Dup nel mazzo:", names.count("Dup"), "magie", len(b.spells))
print("alternative:", b.alternatives)
