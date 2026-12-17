"""
Export stage-2 indicators in the shape the v2 site loads :
  data/processed/v2_rodikliai.json
    { sugeneruota, rodikliai: [ {id, tipas, skaiciavimas, pavadinimas, vienetas, aprasymas, kryptis, saltinis, data,
      faktai, skaitiklis, vardiklis, slenkstis} ],
      reiksmes: { seniunijos: {id: {rodiklis: {reiksme, kiekis}}}, apylinkes: {...} },
      miestas: {rodiklis: {reiksme, kiekis}} }

Reads data/processed/geo/rodikliai_{seniunijos,apylinkes}.csv (script 17).

Publication thresholds (reiksme = null, kiekis kept):
  MIN_GYV       per-resident rates and green m2/resident: 2021 population < 1 500
  MIN_VAIKU     per-child rates: 2021 residents aged 0-14 < 250
  MIN_MOKINIU   walking to school: pupils in the unit's schools < 500
  MIN_RENO      renovation share: apartment buildings on the municipal list < 20
  MIN_GATVIU_KM footway / street ratio: < 2 km of mapped streets
Undefined values (division by zero) are null as well.

kryptis: "daugiau" = a low value may be mentioned next to a proposal; "kontekstas" = never. vaikai (institutions, not
places) and zalieji_plotai (m2 per resident punishes dense areas) are context since the 2026-12-17 review.
"""
import csv
import datetime
import json
import os

GEO = "data/processed/geo"
OUT = "data/processed/v2_rodikliai.json"
MIN_GYV, MIN_VAIKU, MIN_RENO, MIN_GATVIU_KM, MIN_MOKINIU = 1500, 250, 20, 2.0, 500
MIN_RENO_SAKINIUI = 50   # fewer buildings: no "lower than in most areas" sentence
# PARENGTA: all shown indicators reproduced independently by scripts/25_v2_patikra.py
# (2026-12-17, 0 differences). Set back to TIKRINAMA if the inputs or rules change
# until 25 has been re-run.
BUSENA = "PARENGTA"

OSM_DATE = "OpenStreetMap duomenų būklė 2026-10-19"
PORTAL = "per Lietuvos duomenų portalą"
CENSUS = "2021 m. gyventojų ir būstų surašymas, 100 m gardelė (Valstybės duomenų agentūra)"
RODIKLIAI = [
    dict(id="vaikai", tipas="Tenka 1 000 vaikų",
         skaiciavimas="darželių ir mokyklų skaičius ÷ 0–14 m. vaikų skaičius × 1 000",
         pavadinimas="Darželiai ir mokyklos", vienetas="įstaigų 1 000 vaikų (0–14 m.)",
         aprasymas="Kiek darželių ir bendrojo ugdymo mokyklų tenka 1 000 vaikų (0–14 m.).",
         kryptis="kontekstas", saltinis=f"Švietimo ir mokslo institucijų registras (Valstybės duomenų agentūra) ir Nacionalinė švietimo agentūra, per Lietuvos duomenų portalą; {CENSUS}", data="įstaigos 2026-12-17; gyventojai 2021-01-01",
         faktai="F-144", skaitiklis="veikiantys darželiai (ikimokyklinio ugdymo mokyklos) ir bendrojo ugdymo mokyklos, be ligoninių ir įkalinimo įstaigų padalinių",
         vardiklis="0–14 m. gyventojai, 2021", slenkstis=f"vaikų < {MIN_VAIKU}",
         col_n="vaikai_istaigos", col_r="vaikai_istaigos_1000_vaiku", den="vaik"),
    # „kontekstas“: a low share in the centre reflects schools that draw pupils citywide, not a shortage
    dict(id="mokiniai_pesciomis", tipas="Mokinių dalis", tik_seniunijos=True,
         skaiciavimas="mokiniai, gyvenantys iki 15 min. pėsčiomis nuo savo mokyklos ÷ visi tų mokyklų mokiniai × 100 (be specialiųjų ir suaugusiųjų mokyklų bei konservatorijos)",
         pavadinimas="Mokykla pasiekiama pėsčiomis", vienetas="proc. mokinių",
         aprasymas="Kokia dalis mokinių gyvena ne toliau kaip 15 minučių pėsčiomis nuo savo mokyklos. Mokiniai priskirti seniūnijai, kurioje yra mokykla. Dalis mokyklų priima vaikus iš viso miesto, todėl mažesnė reikšmė nebūtinai reiškia, kad mokyklų trūksta.",
         kryptis="kontekstas", saltinis="Valstybės duomenų agentūra, per Lietuvos duomenų portalą (atnaujinta 2025-09-24)", data="2025-09-24", faktai="F-146",
         skaitiklis="mokiniai, gyvenantys iki 15 min. pėsčiomis nuo savo mokyklos", vardiklis="visi tų mokyklų mokiniai",
         slenkstis=f"mokinių < {MIN_MOKINIU}", col_n="mokiniu_pesciomis", col_r="mokiniu_pesciomis_proc", den="mok"),
    dict(id="sveikata", tipas="Tenka 10 000 gyventojų",
         skaiciavimas="sveikatos priežiūros įstaigų ir vaistinių skaičius ÷ gyventojų skaičius × 10 000",
         pavadinimas="Sveikatos įstaigos ir vaistinės", vienetas="objektų 10 000 gyventojų",
         aprasymas="Kiek OpenStreetMap pažymėtų sveikatos priežiūros įstaigų ir vaistinių tenka 10 000 gyventojų.",
         kryptis="daugiau", saltinis=f"OpenStreetMap; {CENSUS}", data=OSM_DATE, faktai="F-070",
         skaitiklis="klinikos, ligoninės, gydytojų kabinetai, odontologijos ir kitos healthcare=* vietos, vaistinės",
         vardiklis="gyventojai, 2021", slenkstis=f"gyventojų < {MIN_GYV:,}".replace(",", "\u00a0"),
         col_n=("sveikatos_istaigos", "vaistines"), col_r="sveikata_10000_gyv", den="gyv"),
    dict(id="socialines_paslaugos", tipas="Kiekis",
         skaiciavimas="socialinių paslaugų vietų skaičius teritorijoje (iš gyventojų skaičiaus nedalijama)",
         pavadinimas="Socialinių paslaugų vietos", vienetas="vietų skaičius",
         aprasymas="Kiek Kauno miesto socialinių paslaugų centro padalinių ir paslaugų vietų yra teritorijoje. Dalis jų aptarnauja visą miestą.",
         kryptis="kontekstas", saltinis="kaunospc.lt kontaktai (adresai patikrinti 2026-10-19)",
         data="adresai 2026-09-14, patikrinta 2026-10-19", faktai="F-071",
         skaitiklis="15 paslaugų vietų (14 tebėra kaunospc.lt kontaktuose)", vardiklis="nėra (kiekis)",
         slenkstis="netaikoma", col_n="socialiniu_paslaugu_taskai", col_r=None, den=None),
    dict(id="zalieji_plotai", tipas="Tenka vienam gyventojui",
         skaiciavimas="žaliųjų plotų plotas (m²) ÷ gyventojų skaičius",
         pavadinimas="Žalieji plotai", vienetas="m² vienam gyventojui",
         aprasymas="Kiek parkų, miškų, pievų ir kitų žaliųjų plotų tenka vienam gyventojui (persidengiantys plotai skaičiuojami vieną kartą).",
         kryptis="kontekstas", saltinis=f"OpenStreetMap; {CENSUS}", data=OSM_DATE, faktai="F-072",
         skaitiklis="žaliųjų plotų sąjunga, apkirpta pagal ribas (ha)", vardiklis="gyventojai, 2021",
         slenkstis=f"gyventojų < {MIN_GYV:,}".replace(",", "\u00a0"), col_n="zaluma_ha", col_r="zaluma_m2_gyv", den="gyv"),
    dict(id="zalieji_plotai_dalis", tipas="Teritorijos dalis",
         skaiciavimas="žaliųjų plotų užimamas plotas ÷ visas teritorijos plotas × 100",
         pavadinimas="Žaliųjų plotų dalis", vienetas="proc. teritorijos",
         aprasymas="Kokią teritorijos dalį užima žalieji plotai.",
         kryptis="daugiau", saltinis="OpenStreetMap; Registrų centras / VRK ribos", data=OSM_DATE, faktai="F-072",
         skaitiklis="žaliųjų plotų sąjunga (ha)", vardiklis="teritorijos plotas", slenkstis="netaikoma",
         col_n="zaluma_ha", col_r="zaluma_ploto_dalis_proc", den=None),
    dict(id="pesciuju_takai", tipas="Santykis",
         skaiciavimas="pėsčiųjų ir dviračių takų ilgis (km) ÷ vietinių gatvių ilgis (km)",
         pavadinimas="Pėsčiųjų ir dviračių takai", vienetas="takų km vienam gatvių km",
         aprasymas="Kiek kilometrų atskirai pažymėtų pėsčiųjų ir dviračių takų tenka vienam vietinių gatvių kilometrui.",
         kryptis="daugiau", saltinis="OpenStreetMap", data=OSM_DATE, faktai="F-073",
         skaitiklis="footway, path, pedestrian, living_street, cycleway (km)",
         vardiklis="residential, service, tertiary, unclassified gatvės (km)",
         slenkstis=f"gatvių < {MIN_GATVIU_KM:g} km", col_n="pesciuju_km", col_r="pesciuju_gatviu_santykis", den="gatv"),
    dict(id="renovacija", tipas="Daugiabučių dalis",
         skaiciavimas="renovuotų daugiabučių skaičius ÷ visų savivaldybės sąrašo daugiabučių skaičius × 100",
         pavadinimas="Renovuoti daugiabučiai", vienetas="proc. daugiabučių",
         aprasymas="Kokia dalis daugiabučių Kauno miesto savivaldybės sąraše pažymėta kaip renovuoti. Šiuo metu renovuojami namai neįskaičiuoti.",
         kryptis="daugiau", saltinis=f"Kauno miesto savivaldybės daugiabučių sąrašas, {PORTAL}", data="2026-01-07", faktai="F-143",
         skaitiklis="daugiabučiai, kurių būklė „Renovuotas“", vardiklis="visi sąrašo daugiabučiai (ir tie, kurių būklė nenurodyta)",
         slenkstis=f"daugiabučių < {MIN_RENO}", col_n="reno_baigta", col_r="reno_baigta_proc", den="reno"),
    dict(id="bibliotekos", tipas="Tenka 100 000 gyventojų", tik_seniunijos=True,
         skaiciavimas="viešųjų bibliotekų skaičius ÷ gyventojų skaičius × 100 000",
         pavadinimas="Viešosios bibliotekos", vienetas="bibliotekų 100 000 gyventojų",
         aprasymas="Kiek Vinco Kudirkos viešosios bibliotekos padalinių ir Ąžuolyno bibliotekos vietų tenka 100 000 gyventojų. Universitetų ir mokyklų bibliotekos neįskaičiuotos.",
         kryptis="daugiau", saltinis=f"Lietuvos nacionalinė Martyno Mažvydo biblioteka, {PORTAL}; {CENSUS}",
         data="bibliotekos 2026-12-17; gyventojai 2021-01-01", faktai="F-145",
         skaitiklis="veikiančių padalinių adresai (tas pats adresas – vieną kartą)", vardiklis="gyventojai, 2021",
         slenkstis=f"gyventojų < {MIN_GYV:,}".replace(",", "\u00a0"),
         col_n="bibliotekos", col_r="bibliotekos_100000_gyv", den="gyv"),
    dict(id="sportas", tipas="Tenka 10 000 gyventojų",
         skaiciavimas="sporto vietų skaičius ÷ gyventojų skaičius × 10 000",
         pavadinimas="Sporto vietos", vienetas="vietų 10 000 gyventojų",
         aprasymas="Kiek OpenStreetMap pažymėtų viešai prieinamų sporto centrų, salių, stadionų ir lauko aikštynų tenka 10 000 gyventojų.",
         kryptis="daugiau", saltinis=f"OpenStreetMap; {CENSUS}", data=OSM_DATE, faktai="F-076",
         skaitiklis="leisure=sports_centre|sports_hall|stadium|pitch|track|fitness_station (be access=private|customers)",
         vardiklis="gyventojai, 2021", slenkstis=f"gyventojų < {MIN_GYV:,}".replace(",", "\u00a0"),
         col_n=("sporto_centrai", "lauko_aikstynai"), col_r="sportas_10000_gyv", den="gyv"),
    dict(id="zaidimu_aiksteles", tipas="Tenka 1 000 vaikų",
         skaiciavimas="žaidimų aikštelių skaičius ÷ 0–14 m. vaikų skaičius × 1 000",
         pavadinimas="Vaikų žaidimų aikštelės", vienetas="aikštelių 1 000 vaikų (0–14 m.)",
         aprasymas="Kiek OpenStreetMap pažymėtų viešų vaikų žaidimų aikštelių tenka 1 000 vaikų (0–14 m.).",
         kryptis="daugiau", saltinis=f"OpenStreetMap; {CENSUS}", data=OSM_DATE, faktai="F-081",
         skaitiklis="leisure=playground (be access=private|customers)", vardiklis="0–14 m. gyventojai, 2021",
         slenkstis=f"vaikų < {MIN_VAIKU}", col_n="zaidimu_aikst", col_r="zaidimu_aikst_1000_vaiku", den="vaik"),
    dict(id="vaiku_dalis", tipas="Gyventojų dalis",
         skaiciavimas="0–14 m. vaikų skaičius ÷ visų gyventojų skaičius × 100",
         pavadinimas="Vaikų dalis", vienetas="proc. gyventojų",
         aprasymas="Kokią gyventojų dalį 2021 m. sudarė 0–14 metų vaikai.",
         kryptis="kontekstas", saltinis=CENSUS, data="2021-01-01", faktai="F-079",
         skaitiklis="0–14 m. gyventojai", vardiklis="visi gyventojai", slenkstis=f"gyventojų < {MIN_GYV:,}".replace(",", "\u00a0"),
         col_n="gyv_0_14_2021", col_r="_vaiku_dalis", den="gyv"),
    dict(id="senjoru_dalis", tipas="Gyventojų dalis",
         skaiciavimas="65 m. ir vyresnių gyventojų skaičius ÷ visų gyventojų skaičius × 100",
         pavadinimas="Vyresnio amžiaus gyventojų dalis", vienetas="proc. gyventojų",
         aprasymas="Kokią gyventojų dalį 2021 m. sudarė 65 metų ir vyresni žmonės.",
         kryptis="kontekstas", saltinis=CENSUS, data="2021-01-01", faktai="F-079",
         skaitiklis="65+ m. gyventojai", vardiklis="visi gyventojai", slenkstis=f"gyventojų < {MIN_GYV:,}".replace(",", "\u00a0"),
         col_n="gyv_65_plius_2021", col_r="_senjoru_dalis", den="gyv"),
]


def num(v):
    if v in ("", None):
        return None
    f = float(v)
    return int(f) if f.is_integer() else f


def value(row, r, is_city):
    cn = r["col_n"]
    kiekis = sum(num(row[c]) or 0 for c in cn) if isinstance(cn, tuple) else num(row[cn])
    if isinstance(kiekis, float):
        kiekis = round(kiekis, 1)
    gyv, vaik = num(row["gyventojai_2021"]), num(row["gyv_0_14_2021"])
    if r["col_r"] is None:
        reiksme = kiekis
    elif r["col_r"] == "_vaiku_dalis":
        reiksme = round(100 * vaik / gyv, 1) if gyv else None
    elif r["col_r"] == "_senjoru_dalis":
        reiksme = round(100 * num(row["gyv_65_plius_2021"]) / gyv, 1) if gyv else None
    else:
        reiksme = num(row[r["col_r"]])
    if not is_city:
        den = r["den"]
        if (den == "gyv" and (gyv or 0) < MIN_GYV) or (den == "vaik" and (vaik or 0) < MIN_VAIKU) \
                or (den == "mok" and (num(row["mokiniu"]) or 0) < MIN_MOKINIU) \
                or (den == "reno" and (num(row["reno_vardiklis"]) or 0) < MIN_RENO) \
                or (den == "gatv" and (num(row["gatviu_km"]) or 0) < MIN_GATVIU_KM):
            reiksme = None
    out = {"reiksme": reiksme, "kiekis": kiekis}
    if not is_city and r["den"] == "reno" and reiksme is not None and num(row["reno_vardiklis"]) < MIN_RENO_SAKINIUI:
        out["maza_imtis"] = True   # value is shown, but the page draws no conclusion from it
    return out


def main():
    out = {"sugeneruota": datetime.date.today().isoformat(), "busena": BUSENA,
           "slenksciai": {"min_gyventoju": MIN_GYV, "min_vaiku_0_14": MIN_VAIKU, "min_mokiniu": MIN_MOKINIU,
                          "min_reno_vardiklis": MIN_RENO, "min_gatviu_km": MIN_GATVIU_KM},
           "rodikliai": [{k: v for k, v in r.items() if k not in ("col_n", "col_r", "den")} for r in RODIKLIAI],
           "reiksmes": {}, "miestas": {}}
    nulls = {}
    for lvl in ("seniunijos", "apylinkes"):
        with open(os.path.join(GEO, f"rodikliai_{lvl}.csv"), encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        out["reiksmes"][lvl] = {}
        for row in rows:
            if row["id"] == "miestas":
                if lvl == "seniunijos":
                    out["miestas"] = {r["id"]: value(row, r, True) for r in RODIKLIAI}
                continue
            out["reiksmes"][lvl][row["id"]] = {r["id"]: value(row, r, False) for r in RODIKLIAI}
        nulls[lvl] = {r["id"]: sum(1 for v in out["reiksmes"][lvl].values() if v[r["id"]]["reiksme"] is None)
                      for r in RODIKLIAI}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"Saved -> {OUT}")
    print("null values per indicator:", json.dumps(nulls, ensure_ascii=False))
    print("city:", json.dumps(out["miestas"], ensure_ascii=False))


if __name__ == "__main__":
    main()
