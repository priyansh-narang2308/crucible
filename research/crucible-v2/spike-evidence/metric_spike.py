# /// script
# dependencies = []
# ///
import argparse, json
from pathlib import Path
p = argparse.ArgumentParser(); p.add_argument("-i", "--input-path", type=Path, required=True); p.add_argument("-o", "--output-path", type=Path, required=True)
a = p.parse_args()
rows = [json.loads(l) for l in a.input_path.read_text().splitlines()]
valid = [r for r in rows if r is not None]
a.output_path.write_text(json.dumps({"crucible_mean_over_valid": (sum(r.get("reward", 0) for r in valid) / len(valid)) if valid else None,
  "n_rows": len(rows), "n_null": len(rows) - len(valid), "raw_rows": rows}))
