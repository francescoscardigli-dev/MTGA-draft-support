import os, sys, tempfile
os.environ["DRAFTBOT_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, "/home/user/MTGA-draft-support/tests")
from test_live import _fake_engine
from draftbot.arenalog.synth import simulate
from draftbot.arenalog.parser import parse_files
from draftbot.config import load_format
from draftbot.live import LiveSession
from draftbot.paths import data_dir

ids = list(range(1000, 1060))
a = simulate(load_format("premier"), ids, event_name="PremierDraft_TRK_20261113", seed=3,
             draft_id="aaaaaaaa-1111-4222-8333-444455556666", with_personal_data=False)
b = simulate(load_format("premier"), ids, event_name="PremierDraft_TRK_20261113", seed=4,
             draft_id="bbbbbbbb-1111-4222-8333-444455556666", with_personal_data=False)
sess = LiveSession()
sess.engines[("TRK", "premier")] = _fake_engine(ids)
for ln in a.lines + b.lines:      # Player-prev.log (draft A) e poi Player.log (draft B), stessa sessione
    sess.feed([ln])
for f in sorted((data_dir() / "drafts").glob("*.log")):
    ds = parse_files([f]).results()
    print(f.name, "-> draft nel file:", [(d.draft_id, sum(len(p.picked) for p in d.picks)) for d in ds])
