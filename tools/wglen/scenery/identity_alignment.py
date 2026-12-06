"""Identity alignment.json for terraingen.acprops / acexport: Aragón's game frame is AC's own frame
(game (x, y_up, z) = AC (x, y, z); docs/PLAN.md §8), so AC x/z map to game x/z unchanged.

    python tools/wglen/scenery/identity_alignment.py <out alignment.json>
"""
import json
import sys
from pathlib import Path

Path(sys.argv[1]).write_text(json.dumps({"ac_mean": [0.0, 0.0], "rot": [[1.0, 0.0], [0.0, 1.0]], "scale": 1.0,
                                         "game_mean": [0.0, 0.0], "_note": "identity: Aragón is built in AC's frame"},
                                        indent=1) + "\n")
