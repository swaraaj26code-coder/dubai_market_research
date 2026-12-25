"""Work out the simulated futures of every stored idea in advance, so that pages open fast.

python tools/simulate.py     run it after changing an idea file, the tax table or the forecast. A test checks it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from dvi import invest, stored  # noqa: E402
from dvi.evaluate import evaluate  # noqa: E402
from dvi.idea import parse  # noqa: E402

if __name__ == "__main__":
    asked = [invest.question(evaluate(parse(text))) for text in stored.scenarios().values()]
    rows = {invest.fingerprint(q): invest.draw(*q) for q in asked}
    (stored.DATA / "runs.json").write_text(json.dumps(rows, separators=(",", ":")) + "\n", "utf-8", newline="\n")
    print(f"{len(rows)} ideas, {invest.RUNS} futures each")
