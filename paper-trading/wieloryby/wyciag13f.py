"""Wyciąga skompresowane migawki 13F (wynik jq z obszaru Firecrawl) z logu sesji i zapisuje JSON w formacie repo."""
import json, sys, re
from pathlib import Path
LOG = Path("/root/.claude/projects/-home-user-FDSFWDSFASD/9a756826-19bb-54a4-bdd2-228574ab0cb6.jsonl")
OUT = Path("/home/user/FDSFWDSFASD/paper-trading/wieloryby")
marker = sys.argv[1]            # numer accession obecny w szukanym wyniku
found = None
for line in LOG.open(encoding="utf-8"):
    if marker not in line or '"stdout"' not in line:
        continue
    rec = json.loads(line)
    def walk(o):
        global found
        if isinstance(o, str) and '"stdout"' in o and marker in o:
            try:
                d = json.loads(o)
            except Exception:
                return
            for a in d["data"]["alexandria"]:
                so = a.get("data", {}).get("stdout")
                if so and marker in so:
                    found = json.loads(so)
        elif isinstance(o, dict):
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(rec)
if not found:
    sys.exit("nie znaleziono")
n = 0
for x in found:
    f = x["f"]
    snap = dict(manager=x["m"], cik=f["cik"], report_date=f["report_date"], filing_date=f["filing_date"],
                acceptance_datetime=f.get("acceptance_datetime"), form=f.get("form"), accession=f["accession_number"],
                source_url=x.get("u"), value_unit=x.get("vu"), total_value=x.get("tv"),
                zrodlo="SEC EDGAR 13F-HR (przez Firecrawl Alexandria, sec-gov/filings/holdings_13f); "
                       f"zapisane {len(x['h'])} największych pozycji akcyjnych (SH) po CUSIP",
                holdings=[dict(shares=h.get("s"), value=h["v"], issuer=h["i"], cusip=h["c"], klasa=h.get("k"),
                               put_call=h.get("p")) for h in x["h"]])
    p = OUT / f"13f-{int(f['cik'])}-{f['report_date']}.json"
    p.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    n += 1
print("zapisano", n)
