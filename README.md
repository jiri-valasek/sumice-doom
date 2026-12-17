# Šumice – retro FPS 🧟

Retro střílečka na enginu Doomu (GZDoom), která se odehrává ve skutečných Šumicích (okres Uherské Hradiště).
Cílové zařízení je **Odroid Go Super s Batocerou**, hraje se ale i na PC.

Tohle je **první demo**: střed obce bez nepřátel, jen na procházení. Mapa je vygenerovaná ze skutečných dat:
domy, silnice, chodníky, Olšava, trať, pole a kopce sedí s realitou.

![Hlavní silnice](docs/hlavni-silnice.png)
![Kostel Narození Panny Marie](docs/kostel.png)
![Letecký pohled](docs/letecky.png)

## Co v demu je

- výřez asi **1,8 × 1,2 km** kolem kostela (hráč se může volně pohybovat skoro po celém)
- **747 domů** s půdorysy z OpenStreetMap, sedlové a valbové střechy, okna podle počtu pater
- dominanty: **kostel s věží a hodinami**, škola, obecní úřad, školka, Válcový mlýn, Hasoňova chalupa, hřbitovní kaple
- **terén ze skutečného výškopisu** ČÚZK (svahy, údolí Olšavy, kopce kolem)
- silnice, chodníky, polní cesty, Olšava a potoky, rybníky, trať, mosty, hřiště
- **2 600 stromů**: zahrady, sady, lesy, jehličnany
- mlha a obloha, ať je vidět, že jsme na vesnici

Všechny textury jsou zatím **provizorní a vygenerované programem**. Později je nahradí fotky šumických fasád.

## Jak hrát

Potřebuješ:
- **`dist/sumice-demo.pk3`** z tohohle repa
- **`freedoom2.wad`** (svobodná náhrada Dooma 2, zdarma na https://freedoom.github.io/download.html)

### Na PC

1. Nainstaluj GZDoom: https://zdoom.org/downloads
2. Spusť:

```bash
gzdoom -iwad freedoom2.wad -file sumice-demo.pk3
```

Nebo přetáhni `sumice-demo.pk3` na `gzdoom.exe` a vyber Freedoom: Phase 2.

### Na Odroidu (Batocera)

> Pozor, **zatím neověřeno.** Nejdřív je potřeba zjistit, jestli Batocera na Odroidu Go Super
> obsahuje GZDoom. Poznáš to podle složky `/userdata/roms/gzdoom`.

1. Do `/userdata/roms/gzdoom/` nakopíruj `freedoom2.wad`, `sumice-demo.pk3` a `dist/Sumice.gzdoom`.
2. V Batoceře aktualizuj seznam her a spusť **Sumice** v sekci GZDoom.

Soubor `Sumice.gzdoom` obsahuje jen parametry pro GZDoom (cesty k WADu a pk3).

**Výkon:** mapa má asi 25 000 sektorů a 39 000 čar. Na PC je to v pohodě, na slabém procesoru Odroidu to může
být těžké. Zobrazení FPS zapneš v konzoli GZDoomu příkazem `vid_fps 1`.
Kdyby to sekalo, umí generátor síť prořídit nebo výřez zmenšit.

## Jak to funguje

```
data/map.json, data/heights.bin   herní data Šumic (z projektu sumice-hra, viz jeho HANDOFF.md)
tools/build_map.py                data -> mapa UDMF (build/TEXTMAP)
tools/make_textures.py            procedurální textury, stromy a obloha (build/pk3/)
tools/build_pk3.py                složí build/sumice.pk3
pk3src/                           ručně psané soubory hry (MAPINFO, DECORATE, CREDITS)
tools/shots.sh, tools/debugcam/   screenshoty v GZDoomu bez monitoru (pro ladění)
build.sh                          postaví všechno -> dist/sumice-demo.pk3
```

Generátor mapy:
1. převede data do souřadnic Doomu: **1 m = 32 jednotek**, počátek u kostela, osa Y na sever
2. vrstvy (domy, mosty, voda, koleje, silnice, chodníky, cesty, plochy) "vyřeže" podle priority, aby se nepřekrývaly
3. všechny hranice spojí do rovinné sítě a s pomocnými body ji rozdělí na trojúhelníky
4. každý trojúhelník terénu je sektor se **šikmou podlahou** podle výškopisu (UDMF `floorplane`)
5. každá plocha střechy je sektor se šikmou podlahou podle tvaru střechy. Stěny domů jsou "lower" textury mezi terénem a střechou.

Sestavení (Python 3.10+):

```bash
pip install numpy pillow shapely triangle
```
```bash
./build.sh
```

## Licence a zdroje

- Mapová data © přispěvatelé **OpenStreetMap** (ODbL)
- Výškopis © **ČÚZK**, DMR 5G (otevřená data)
- Freedoom (není součástí repa) © projekt Freedoom, licence BSD
