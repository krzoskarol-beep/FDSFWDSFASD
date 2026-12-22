"""AUDIT V2 pkt 7: odsetek wykonań zweryfikowanych L2 i przyczyny braków — na KOPII bazy (oryginał bez zmian).

Użycie: PYTHONPATH=. python quant_lab/audit/scripts/v2_l2_coverage.py <lab.sqlite>
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

from quant_lab import db, l2

with tempfile.TemporaryDirectory() as d:
    cp = Path(d) / "copy.sqlite"
    shutil.copy(sys.argv[1], cp)
    conn = db.connect(cp)
    print(json.dumps(l2.coverage(conn), ensure_ascii=False, indent=1))
