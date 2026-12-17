# Kaunas iš arčiau

Kaip gyvena kiekviena Kauno seniūnija ir rinkimų apylinkė: darželiai ir mokyklos, sveikatos priežiūra, žaluma, renovacija – teritorijos palygintos tarpusavyje.

Rodikliai yra kelių rūšių: kiek įstaigų, vietų ar ploto tenka gyventojams ar vaikams; kokią dalį sudaro tam tikra grupė (pvz., renovuoti daugiabučiai); dviejų dydžių santykis; paprastas kiekis. Kaip skaičiuojamas kiekvienas rodiklis, nurodyta puslapio skiltyje „Apie duomenis“ ir faile `v2/data/rodikliai.json` (laukai `tipas`, `skaiciavimas`).

**Puslapis:** atidarykite `index.html` naršyklėje arba apsilankykite [kaunas.pages.dev](https://kaunas.pages.dev/). Tai vienas savarankiškas failas – visi duomenys jame, serverio nereikia.

**Politinė reklama.** Puslapį iš viešų duomenų neatlygintinai parengė Inga Popovaitė (LŽP) koalicijos „Kaunas gali geriau“ (Laisvės partija ir Lietuvos žaliųjų partija) kampanijai. Skirta 2027 m. savivaldybių tarybų ir merų rinkimams. Duomenis teikiančios institucijos šio puslapio nerengė ir jo nevertina. Tai nėra oficiali statistika.

## Kas čia yra

```
index.html              puslapis – vienas failas su įdėtais duomenimis
v2/index.html           puslapio šaltinis (duomenys – v2/data/)
v2/data/                žemėlapio ribos (GeoJSON) ir rodiklių reikšmės, kurias naudoja puslapis
data/processed/         apdoroti duomenys: rodikliai seniūnijoms ir apylinkėms (CSV), įstaigų sąrašai
scripts/                skriptai, kurie atsisiunčia pirminius duomenis ir juos apdoroja
```

Pirminiai duomenys (`data/raw/`, ~200 MB) į repozitoriją nededami – juos atsisiunčia `scripts/*_fetch_*.py`.

## Kaip atkurti

Reikia Python 3 su `shapely`, `pyproj` ir `pyshp` (`pip install shapely pyproj pyshp`).

```
python3 scripts/14_fetch_geografija.py      # ribos, gyventojų gardelė, rinkimų apylinkės
python3 scripts/15_geografija_kaunas.py
python3 scripts/16_fetch_osm_rodikliai.py   # OpenStreetMap objektai
python3 scripts/26_fetch_dataportal.py      # darželiai, mokyklos, mokiniai, daugiabučiai, bibliotekos
python3 scripts/17_rodikliai_ribose.py      # objektai → seniūnijos ir apylinkės, vienam gyventojui
python3 scripts/18_v2_eksportas.py
python3 scripts/22_v2_build_data.py         # → v2/data/
python3 scripts/23_v2_standalone.py         # → vienas failas v2/dist/atlasas.html
python3 scripts/25_v2_patikra.py            # nepriklausomas perskaičiavimas ir palyginimas
node scripts/28_sakiniu_patikra.js          # ar teisingi sakiniai „mažiau nei daugumoje“
```

Socialinių paslaugų vietos gaunamos skriptu `04`.

## Svarbu skaitant duomenis

- Rodikliai rodo paslaugų ir infrastruktūros **pasiūlą** – ne jų kokybę ir ne tai, ar yra laisvų vietų.
- Žmonės naudojasi paslaugomis ir už savo teritorijos ribų, ypač prie ribų ir miesto centre.
- Gyventojų skaičius – 2021 m. surašymo 100 m gardelė, paskirstyta pagal ribas. Naujuose kvartaluose gyventojų nuo to laiko gali būti daugiau.
- Rinkimų apylinkės – 2027 m. kovo 7 d. savivaldybių tarybų ir merų rinkimų ribos (VRK, 2026-10-27).
- OpenStreetMap duomenys ne visur išsamūs.
- Daugiabučių sąrašas – 2026 m. sausio. Dalies namų būklė jame nenurodyta; jie įskaičiuoti į bendrą namų skaičių, bet ne į renovuotus.

## Šaltiniai ir licencijos

| Duomenys | Šaltinis | Licencija |
|---|---|---|
| Žemėlapio objektai (sveikata, žaluma, sportas, takai, žaidimų aikštelės) | © OpenStreetMap bendraautoriai | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/) |
| Seniūnijų ribos | Registrų centras, Adresų registras ([data.gov.lt/datasets/1346](https://data.gov.lt/datasets/1346/)) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.lt) |
| Rinkimų apylinkių ribos (2027 m. savivaldybių rinkimai) ir rinkėjų skaičius (2024 m. Seimo rinkimai) | © Vyriausioji rinkimų komisija | teikiama neatlygintinai, nurodant pirminį šaltinį |
| Gyventojai pagal 100 m gardelę (2021 m. surašymas) | Valstybės duomenų agentūra ([data.gov.lt/datasets/1911](https://data.gov.lt/datasets/1911/)) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.lt) |
| Renovuoti daugiabučiai | Kauno miesto savivaldybė, per [Lietuvos duomenų portalą](https://dataportal.gov.lt) | licencija nenurodyta |
| Darželiai ir mokyklos | Švietimo ir mokslo institucijų registras (Valstybės duomenų agentūra) ir Nacionalinė švietimo agentūra, per Lietuvos duomenų portalą | licencija nenurodyta |
| Mokiniai, gyvenantys netoli savo mokyklos | Valstybės duomenų agentūra, per Lietuvos duomenų portalą | licencija nenurodyta |
| Viešosios bibliotekos | Lietuvos nacionalinė Martyno Mažvydo biblioteka, per Lietuvos duomenų portalą | licencija nenurodyta |
| Socialinių paslaugų vietos | Kauno miesto socialinių paslaugų centras (kaunospc.lt) | vieši kontaktai |

Iš OpenStreetMap išvesti duomenys (žemėlapio objektų skaičiai ir iš jų apskaičiuoti rodikliai) platinami pagal ODbL 1.0. Kitų duomenų naudojimo sąlygas nustato jų teikėjai. Duomenų portalo lentelių čia nedubliuojame – jas atsisiunčia skriptas `26`.
