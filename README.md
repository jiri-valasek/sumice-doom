# Šumice – retro FPS 🧟

Retro střílečka na enginu Doomu (GZDoom), která se odehrává ve skutečných Šumicích (okres Uherské Hradiště).
Cílové zařízení je **Odroid Go Super s Batocerou**, hraje se ale i na PC.

Tohle je **první demo**: střed obce bez nepřátel, jen na procházení. Mapa je vygenerovaná ze skutečných dat:
domy, silnice, chodníky, Olšava, trať, pole a kopce sedí s realitou.

![Hlavní silnice](docs/hlavni-silnice.png)
![Kostel Narození Panny Marie](docs/kostel.png)
![Věž kostela](docs/vez.png)

## Co v demu je

- výřez asi **1,8 × 1,2 km** kolem kostela (hráč se může volně pohybovat skoro po celém)
- **747 domů** s půdorysy z OpenStreetMap, sedlové a valbové střechy, okna podle počtu pater
- dominanty: **kostel s věží a hodinami**, škola, obecní úřad, školka, Válcový mlýn, Hasoňova chalupa, hřbitovní kaple
- **terén ze skutečného výškopisu** ČÚZK (svahy, údolí Olšavy, kopce kolem)
- silnice, chodníky, polní cesty, Olšava a potoky, rybníky, trať, mosty, hřiště
- **2 600 stromů**: zahrady, sady, lesy, jehličnany
- **vzhled jako Doom z roku 1993**: paleta Doomu (256 barev), rozlišení 320 × 200, softwarový renderer,
  špinavé textury s plastickými hranami, stromy s tmavým obrysem, malovaná obloha s lesem na obzoru

Všechny textury jsou zatím **vygenerované programem** (`tools/make_textures.py`). Později k nim přibudou fotky šumických fasád.

### Retro vzhled

Pravý doomovský vzhled zapnou dva parametry GZDoomu (jsou už v souboru `Sumice.gzdoom` a v příkazu níž):

- `+vid_rendermode 0`: softwarový renderer s paletou (jako původní Doom, světlo do dálky tmavne po skocích)
- `+vid_scalemode 6`: vnitřní rozlišení 320 × 200

Mod si je zatím nastavit sám nesmí. Až z dema bude samostatná hra s vlastním IWADem, nastaví se samy (lump `DEFCVARS`).

## Jak hrát

Potřebuješ:
- **`dist/sumice-demo.pk3`** z tohohle repa
- **`freedoom2.wad`** (svobodná náhrada Dooma 2, zdarma na https://freedoom.github.io/download.html)

### Na PC

1. Nainstaluj GZDoom: https://zdoom.org/downloads
2. Spusť:

```bash
gzdoom -iwad freedoom2.wad -file sumice-demo.pk3 +vid_rendermode 0 +vid_scalemode 6
```

Na Windows to samé napiš do zástupce `gzdoom.exe` (Vlastnosti → Cíl).

### Na Odroidu (Batocera)

> Pozor, **zatím neověřeno.** Nejdřív je potřeba zjistit, jestli Batocera na Odroidu Go Super
> obsahuje GZDoom. Poznáš to podle složky `/userdata/roms/gzdoom`.

1. Do `/userdata/roms/gzdoom/` nakopíruj `freedoom2.wad`, `sumice-demo.pk3` a `dist/Sumice.gzdoom`.
2. V Batoceře aktualizuj seznam her a spusť **Sumice** v sekci GZDoom.

Soubor `Sumice.gzdoom` obsahuje jen parametry pro GZDoom: cesty k WADu a pk3 a retro vzhled.

**Výkon:** mapa má asi 25 000 sektorů a 39 000 čar. Na PC je to v pohodě, na slabém procesoru Odroidu to může
být těžké. Zobrazení FPS zapneš v konzoli GZDoomu příkazem `vid_fps 1`. Softwarový renderer v 320 × 200 by měl být pro Odroid spíš úleva.
Kdyby to sekalo, umí generátor síť prořídit nebo výřez zmenšit.

## Jak to funguje

```
data/map.json, data/heights.bin   herní data Šumic (z projektu sumice-hra, viz jeho HANDOFF.md)
tools/build_map.py                data -> mapa UDMF (build/TEXTMAP)
tools/make_textures.py            retro textury, stromy a obloha v paletě Doomu (build/pk3/)
tools/playpal.npy                 paleta Doomu (PLAYPAL z Freedoomu)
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
- Paleta PLAYPAL a Freedoom (není součástí repa) © projekt Freedoom, licence BSD
