# Šumice – retro FPS 🧟

Retro střílečka na enginu Doomu (GZDoom), která se odehrává ve skutečných Šumicích (okres Uherské Hradiště).
Cílové zařízení je **Odroid Go Super s Batocerou**, hraje se ale i na PC.

Tohle je **první demo**: střed obce s pár monstry z Freedoomu. Mapa je vygenerovaná ze skutečných dat:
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
- **34 monster z Freedoomu** po ulicích: u kostela zombíci, dál brokovníci a impové, na okrajích i démoni
  (na lehké obtížnosti jen polovina)
- u věže kostela **brokovnice**, náboje a lékárnička, po vsi další náboje a zdraví
- **vzhled jako Doom z roku 1993**: paleta Doomu (256 barev), rozlišení 640 × 400 s ostrými pixely,
  špinavé textury s plastickými hranami, stromy s tmavým obrysem, malovaná obloha s lesem na obzoru

Všechny textury jsou zatím **vygenerované programem** (`tools/make_textures.py`). Později k nim přibudou fotky šumických fasád.

### Retro vzhled

Doomovský vzhled zapínají parametry GZDoomu (jsou už v `dist/Sumice.bat`, `dist/Sumice.gzdoom` a v příkazu níž):

- `+vid_scalemode 2 +vid_scale_linear 0`: vnitřní rozlišení 640 × 400, ostré pixely (`6` = původních 320 × 200,
  na velké obrazovce je ale dálka nečitelná)
- `+gl_texture_filter 0 +gl_texture_filter_anisotropic 1`: textury bez vyhlazování
- `+gl_tonemap 5`: výstup převedený do palety Doomu
- `+gl_lightmode 1`: softwarové světlo jako v Doomu, ale bez blátivé tmy v dálce
- `+st_scale 2`: stavový řádek ve velikosti jako v původním Doomu
- `+vid_rendermode 4`: hardwarový renderer. Softwarový (`0`) vypadá ještě autentičtěji, ale na některých
  počítačích kreslí šikmý terén špatně (pruhy přes celou obrazovku), takže ho nepoužíváme.

Mod si tyhle volby zatím nastavit sám nesmí. Až z dema bude samostatná hra s vlastním IWADem, nastaví se samy (lump `DEFCVARS`).
GZDoom si je uloží napořád. Pro jiné hry je vrátíš v menu Options → Display Options, nebo spuštěním s `+vid_scalemode 0 +gl_texture_filter 4`.

## Jak hrát

Potřebuješ:
- **`dist/sumice-demo.pk3`** z tohohle repa
- **`freedoom2.wad`** (svobodná náhrada Dooma 2, zdarma na https://freedoom.github.io/download.html)

### Na PC

1. Nainstaluj GZDoom: https://zdoom.org/downloads
2. Do složky s `gzdoom.exe` dej `freedoom2.wad`, `sumice-demo.pk3` a `dist/Sumice.bat`.
3. Poklepej na `Sumice.bat`. Nebo spusť ručně:

```bash
gzdoom -iwad freedoom2.wad -file sumice-demo.pk3 +vid_rendermode 4 +vid_scalemode 2 +vid_scale_linear 0 +gl_texture_filter 0 +gl_texture_filter_anisotropic 1 +gl_tonemap 5 +gl_lightmode 1 +st_scale 2
```

### Na Odroidu (Batocera)

> Pozor, **zatím neověřeno.** Nejdřív je potřeba zjistit, jestli Batocera na Odroidu Go Super
> obsahuje GZDoom. Poznáš to podle složky `/userdata/roms/gzdoom`.

1. Do `/userdata/roms/gzdoom/` nakopíruj `freedoom2.wad`, `sumice-demo.pk3` a `dist/Sumice.gzdoom`.
2. V Batoceře aktualizuj seznam her a spusť **Sumice** v sekci GZDoom.

Soubor `Sumice.gzdoom` obsahuje jen parametry pro GZDoom: cesty k WADu a pk3 a retro vzhled.

**Výkon:** mapa má asi 25 000 sektorů a 39 000 čar. Na PC je to v pohodě, na slabém procesoru Odroidu to může
být těžké. Zobrazení FPS zapneš v konzoli GZDoomu příkazem `vid_fps 1`. Na Odroidu (obrazovka 854 × 480) se dá zkusit i `+vid_scalemode 6` (320 × 200), ulehčí to výkonu.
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
