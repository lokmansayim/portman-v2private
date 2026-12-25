import sys
from pathlib import Path

from araclar.kaplama_resmi import ciz

if len(sys.argv) != 2:
    raise SystemExit("kullanım: python -m araclar.kaplama_resmi <klasör>")
print("\n".join(str(p) for p in ciz(Path(sys.argv[1]))))
