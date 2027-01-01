"""Compare measured geometry from geometry.py and preview.sh. No DOM content."""

import json
import sys
from pathlib import Path

ref, actual = map(Path, sys.argv[1:])
print("scene\tselector\tdx\tdy\tdw\tdh")
for file in sorted(actual.glob("*-*.json")):
    a = json.loads((ref / file.name).read_text())
    b = json.loads(file.read_text())
    for key in sorted(a.keys() | b.keys()):
        if key in a and key in b:
            delta = [y - x for x, y in zip(a[key], b[key])]
            if max(map(abs, delta)) > 4:
                print(file.stem, key, *delta, sep="\t")
        else:
            print(file.stem, key, "MISSING" if key in a else "EXTRA", sep="\t")
