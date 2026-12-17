"""
Fetch Kaunas tables from the Lithuanian Data Portal API (State Data Agency, api.dataportal.gov.lt)
and reduce them to the point lists scripts 17 and 25 use (added 2026-12-17).

  188764867 pastatai           Kauno m. savivaldybė: apartment buildings, condition (bukle)   -> renovacija
  188600177 svietimo_istaiga   State Data Agency copy of the institutions register (ŠMIR)     -> kindergartens
  305238040 bugdymo_mokykla    National Agency for Education: general-education schools       -> schools
  188600177 bui_teritorijos15min  State Data Agency: pupils living within 15 min of their school -> walking to school
  290757560 bibliotekos        National Library: library branches                             -> libraries

Only the columns needed are requested; no tables or columns about individual people.

Raw:       data/raw/dataportal/<table>.json  (+ manifest.json: date, row counts, sha256)
Processed: data/processed/dataportal_svietimas.csv, dataportal_mokiniai_pesciomis.csv,
           dataportal_bibliotekos.csv

Rules
  - Kindergartens: active, main type „Ikimokyklinio ugdymo mokykla“, except hospital/sanatorium schools.
  - Schools: active (not de-registered), except units in places of detention.
  - Walking to school: active Kaunas schools found in the State Data Agency table, except special and adult
    schools, the conservatoire and places of detention. An empty count means 0: the table has no zeros at all,
    while counts as low as 1 are published. Counts per school only, nothing about individual pupils.
  - Libraries: V. Kudirka city library and Kaunas county Ąžuolynas library; active branches reduced to
    distinct street addresses, so funds, departments and summer reading rooms are not counted twice.
Run from dashboardai/atlasas/:  python3 scripts/26_fetch_dataportal.py
"""
import csv
import hashlib
import json
import os
import re
import urllib.request
from collections import Counter
from datetime import date

API = "https://api.dataportal.gov.lt/v1/data/organizations/{}/tables/{}/query"
RAW, OUT = "data/raw/dataportal", "data/processed"
TABLES = {
    "pastatai": ("188764867", None,
                 "vda_id,seniunija,butu_sk,statybos_metai,bukle,geometrija,duomenu_atnaujinimas"),
    "svietimo_istaiga": ("188600177", "sav_pav=Kauno m. sav.",
                         "ins_kodas,ins_pavad_lt,ins_ireg_smir_data,ins_isreg_smir_data,ins_pask_grupe,"
                         "ins_pagr_tipas,koord_x,koord_y"),
    "bugdymo_mokykla": ("305238040", "sav_pav=Kauno m. sav.",
                        "ins_kodas,ins_pavad_lt,ins_ireg_smir_data,ins_isreg_smir_data,ins_pagr_tipas,"
                        "ar_padalinys,koord_x,koord_y"),
    "bui_teritorijos15min": ("188600177", "keliavimo_budas=pėsčiomis",
                             "laikas_min,ins_kodas,ins_pavad_lt,is_viso_mokiniu,teritorijoje_mokiniu,"
                             "keliavimo_budas,naujinimo_data"),
    "bibliotekos": ("290757560", "adresas._co=Kaunas",
                    "bibliotekos_id,pavadinimas,biblioteka_aktyvi,padalin_pavadinimas,padalin_aktyvus,"
                    "atnaujinta,adresas,koord"),
}
DETENTION = re.compile(r"tardymo izoliator|kalėjimo skyri", re.I)
NOT_LOCAL = {"Specialioji mokykla", "Suaugusiųjų mokykla", "Konservatorija"}
PUBLIC_LIB = ("Vinco Kudirkos viešoji biblioteka", "Ąžuolyno biblioteka")


def fetch(org, table, flt, select):
    body = {"limit": 100000, "select": select}
    if flt:
        body["filter"] = flt
    req = urllib.request.Request(API.format(org, table), json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "User-Agent": "generic-client/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.load(r)
    assert len(d["data"]) == d["total"], f"{table}: {len(d['data'])} of {d['total']} rows"
    return d["data"]


def write(name, rows):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    os.makedirs(RAW, exist_ok=True)
    data, manifest = {}, {"atsisiusta": date.today().isoformat(), "lenteles": {}}
    for t, (org, flt, sel) in TABLES.items():
        rows = data[t] = fetch(org, t, flt, sel)
        rows.sort(key=lambda r: json.dumps(r, ensure_ascii=False, sort_keys=True))
        blob = json.dumps(rows, ensure_ascii=False, indent=0).encode()
        with open(os.path.join(RAW, f"{t}.json"), "wb") as f:
            f.write(blob)
        manifest["lenteles"][t] = {"organizacija": org, "filtras": flt, "eiluciu": len(rows),
                                   "sha256": hashlib.sha256(blob).hexdigest()}
    with open(os.path.join(RAW, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    edu = []
    for r in data["svietimo_istaiga"]:
        if r["ins_isreg_smir_data"] or r["ins_pagr_tipas"] != "Ikimokyklinio ugdymo mokykla" \
                or "ligoninės" in (r["ins_pask_grupe"] or ""):
            continue
        edu.append({"kodas": str(r["ins_kodas"]), "pavadinimas": r["ins_pavad_lt"], "rusis": "darzelis",
                    "x_lks": r["koord_x"], "y_lks": r["koord_y"]})
    for r in data["bugdymo_mokykla"]:
        if r["ins_isreg_smir_data"] or DETENTION.search(r["ins_pavad_lt"]):
            continue
        edu.append({"kodas": str(r["ins_kodas"]), "pavadinimas": r["ins_pavad_lt"], "rusis": "mokykla",
                    "x_lks": r["koord_x"], "y_lks": r["koord_y"]})
    assert len({e["kodas"] for e in edu}) == len(edu), "institution code used twice"
    edu.sort(key=lambda e: (e["rusis"], e["pavadinimas"]))
    write("dataportal_svietimas.csv", edu)

    group = {str(r["ins_kodas"]): r["ins_pask_grupe"] for r in data["svietimo_istaiga"]}
    walk = {str(r["ins_kodas"]): r for r in data["bui_teritorijos15min"]}
    assert len(walk) == len(data["bui_teritorijos15min"]) and {r["laikas_min"] for r in walk.values()} == {15}
    pupils = [{"kodas": e["kodas"], "pavadinimas": e["pavadinimas"], "mokiniu": walk[e["kodas"]]["is_viso_mokiniu"],
               "pesciomis_15min": walk[e["kodas"]]["teritorijoje_mokiniu"] or 0, "x_lks": e["x_lks"], "y_lks": e["y_lks"]}
              for e in edu if e["rusis"] == "mokykla" and e["kodas"] in walk and group.get(e["kodas"]) not in NOT_LOCAL]
    write("dataportal_mokiniai_pesciomis.csv", pupils)

    lib = {}
    for r in data["bibliotekos"]:
        if r["biblioteka_aktyvi"] != "ACTIVE" or not r["padalin_aktyvus"] \
                or not r["pavadinimas"].endswith(PUBLIC_LIB):
            continue
        adr = re.sub(r", (LT-)?\d{5}$", "", r["adresas"].replace("Lietuvos Respublika, Kaunas, ", ""))
        adr = adr.replace(".,", ".")
        n, e = map(float, re.search(r"\(([\d.]+) ([\d.]+)\)", r["koord"]).groups())
        lib.setdefault((r["pavadinimas"], adr), {"biblioteka": r["pavadinimas"], "adresas": adr, "x_lks": e, "y_lks": n})
    lib = sorted(lib.values(), key=lambda x: (x["biblioteka"], x["adresas"]))
    write("dataportal_bibliotekos.csv", lib)

    print({t: len(r) for t, r in data.items()})
    print("svietimas", Counter(e["rusis"] for e in edu), "| bibliotekos", Counter(x["biblioteka"] for x in lib))
    print("mokiniai pesciomis: mokyklu", len(pupils), "mokiniu", sum(p["mokiniu"] for p in pupils),
          "15 min", sum(p["pesciomis_15min"] for p in pupils))
    print("pastatai bukle", Counter(r["bukle"] for r in data["pastatai"]).most_common(4),
          "atnaujinta", Counter(r["duomenu_atnaujinimas"][:10] for r in data["pastatai"]))


if __name__ == "__main__":
    main()
