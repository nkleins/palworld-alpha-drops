# Palworld: Alpha-Pals droppen wieder ihre Normal-Items — Design / Plan

**Datum:** 2026-07-30

## Problem

Vanilla Palworld: Alpha-(Boss-)Pals haben in der Loot-Table dieselben Items wie
ihre Normal-Version stehen, aber **alle Drop-Werte auf 0**. Beim Töten/Schlachten
gibt es daher nur die Spezial-Parts (Civilisation Parts o. ä.), nicht die
normalen Drops. Das ist die Vanilla-Design-Entscheidung, die wir rückgängig
machen wollen.

**Ziel:** Alpha-Drops = Normal-Drops **+** die Spezial-Parts.

## Ziele

- Für jeden Alpha-Pal die Drop-Werte (Rate/Menge/Min/Max) der Normal-Version
  übernehmen.
- Die Spezial-Parts, die es nur beim Alpha gibt, unverändert erhalten.
- Umsetzung als **serverseitige Override-Pak-Mod**. Der Save wird nie berührt.
- Vollständig **automatisiert per Skript** — keine ~600 Einträge von Hand —
  und nach Spiel-Updates reproduzierbar.

## Nicht-Ziele (YAGNI)

- Kein Balancing über „= Normal" hinaus (keine erhöhten Raten, keine neuen Items).
- Keine Client-Verteilung — Loot ist serverseitig, nur der Server bekommt die Mod.
- Kein UE4SS / PalSchema — läuft nicht auf der nativen Linux-Binary.
- Kein Umbau des Server-Setups (Wine/Windows-Binary). Nur relevant, falls Phase 2
  zeigt, dass die Linux-Binary gar keine Override-Paks lädt.

## Kontext & Constraints

- **Server:** Palworld dedicated, **native Linux-Binary**, im Docker
  (thijsvanloef-Image), Auto-Update beim Boot.
- **Zugriff:** SSH auf den Docker-Host (`docker cp` / `exec` / `restart`).
- **Build-Rechner:** Windows (UAssetGUI ist ein Windows-Tool). Python 3.12 vorhanden.
- **Kernrisiko:** Lädt die native Linux-Binary Override-Paks aus `~mods`?
  → wird in **Phase 2** empirisch geklärt (Gate).

## Architektur / Build-Pipeline

```
Spiel-Archive (.pak/.utoc/.ucas)
  --[repak unpack]------------------> DT_*.uasset
  --[UAssetGUI tojson + Mappings.usmap]--> DT_*.json
  --[transform.py: Alpha-Zeile = Normal-Werte + Parts]--> DT_*_patched.json
  --[UAssetGUI fromjson]------------> DT_*.uasset (gepatcht)
  --[repak pack]--------------------> zzz_AlphaDrops_P.pak
  --[docker cp]---------------------> /palworld/Pal/Content/Paks/~mods/
  --[docker restart]----------------> Server lädt die Mod
```

## Betroffene Daten (in Phase 0 zu bestätigen)

- `DT_PalDropItem` — Drop-Items pro Pal (wahrscheinlich die Haupttabelle).
- `DT_ItemLotteryDataTable` — Lottery/Chance-Verknüpfung (evtl. mitbetroffen).
- **Zu klären:** Row-Key-Konvention der Alpha- vs. Normal-Zeilen (z. B. `BOSS_`-Präfix?)
  und wie die Zuordnung Alpha → Normal eindeutig ableitbar ist.
- **Zu klären:** Nutzt „Schlachten" (Meat Cleaver) dieselbe Tabelle wie Kill-Drops?

## Transform-Logik

Für jede als Alpha erkannte Zeile:

1. Finde die zugehörige Normal-Zeile.
2. Übernimm für jeden Item-Slot Rate/Min/Max der Normal-Version.
3. Slots, die es nur beim Alpha gibt (Parts), unangetastet lassen.
4. Slots, die die Normal-Version hat, der Alpha aber nicht: hinzufügen.

**Edge Cases:** Einzigartige Bosse ohne Normal-Gegenstück → überspringen und loggen.

## Test-Strategie (Gate in Phase 2)

Keine künstlichen Test-Werte. Die erste Version enthält direkt die **echte
Loot-Table** (Alpha = Normal-Werte + Parts). Grund: Alphas droppen aktuell nur
~2 Items und nichts aus ihrer Normal-Version — die echten Normal-Drops aufploppen
zu sehen, ist also ohnehin ein sofort sichtbares, unmissverständliches Signal.

Die Diagnose-Sicherung („ist unsere Datei korrekt?") passiert stattdessen zur
**Build-Zeit**, unabhängig vom Laufzeit-Test:

- `tojson` parst sauber → `usmap` passt zur Version.
- Gepatchtes JSON enthält die erwarteten Werte (Stichprobe vor dem Packen).
- `fromjson` + `repak pack` laufen fehlerfrei → valide Pak.

Damit ist vor dem Deploy schon abgesichert, dass die Datei korrekt ist; im Spiel
bleibt nur noch die eine offene Frage — **lädt der Server die Pak?**

- **Normal-Drops erscheinen am Alpha** → Server lädt Paks, fertig.
- **Keine Änderung** (obwohl Build sauber, Pak in `~mods`, Server neu gestartet)
  → Server mountet keine Override-Paks → **Plan B**.

**Plan B** (nur falls nötig): Variante 2 (Original-Archiv ersetzen + Auto-Update aus)
oder Wine/UE4SS-Umbau. Separater Entscheid.

## Deployment & Rollback

- **Deploy:** `docker cp` der `.pak` nach `~mods/`, dann `docker restart`.
- **Rollback:** `.pak` löschen, restart → wieder vanilla. Kein Save-Risiko.

## Wartung

Nach größeren Spiel-Updates: ggf. neue `usmap`, Pipeline neu laufen lassen
(das Skript bleibt gleich). Alles versioniert im Repo.

## Tools & Prerequisites

- **repak** — UE-Pak un/packen.
- **UAssetGUI** — uasset ↔ json (braucht `Mappings.usmap` passend zur Spielversion).
- **Python 3.12** — Transform-Skript.
- **Mappings.usmap** — GitHub: `elliotks/Palworld-FModel` oder
  `PalworldModding/UsefulFiles`; Fallback: selbst dumpen mit Dumper-7.

## Phasen (Fahrplan)

- **Phase 0 — Recon:** Version + Paks vom Server ziehen; DT-Struktur & Row-Naming
  bestätigen; passende `usmap` holen.
- **Phase 1 — Toolchain:** repak + UAssetGUI einrichten; unpack → tojson einmal
  manuell durchspielen.
- **Phase 2 — Erste echte Mod + Gate:** die echte Loot-Table bauen (mit
  Build-Validierung), deployen, **Gate** prüfen (lädt der Server Paks?).
- **Phase 3 — Transform-Skript:** normal → alpha, mit Logging der Edge-Cases.
- **Phase 4 — Echte Mod:** bauen, deployen, an mehreren Alphas verifizieren.
- **Phase 5 — Doku & Wartungsnotiz** im Repo.

## Umsetzung & Ergebnisse (Stand 2026-07-30)

**Bestätigter Mechanismus:** Jede Alpha-Zeile heißt `BOSS_<X>…`, das Normal-Pendant
`<X>…`. Die Devs haben die Normal-Items in die `BOSS_`-Zeile kopiert und deren
`Rate` auf 0 gesetzt (`min`/`Max` erhalten); rarere Normal-Items fehlen teils ganz.
Jede Zeile hat fix 10 Slots (`ItemId{n}`/`Rate{n}`/`min{n}`/`Max{n}`), leere = `None`.

**Beide Tabellen** `DT_PalDropItem` und `DT_PalDropItem_Common` sind struktur- und
inhaltsgleich betroffen → beide werden identisch gepatcht.

**Transform** (`scripts/transform.py`): pro `BOSS_`-Zeile mit Normal-Pendant jedes
echte Normal-Drop (Rate>0) auf Normal-Werte setzen — vorhandenes Item entnullen,
fehlendes in freien Slot ergänzen, Parts unangetastet.

**Ergebnis je Tabelle:** 406 BOSS-Zeilen, davon 370 gepatcht (903 Items entnullt,
91 ergänzt), 17 Overflow (nur volle `_070`-Raidbosse), 36 ohne Normal-Pendant
übersprungen (Menschen-/Arena-Bosse). 0 Normal-Zeilen verändert; Parts 334/334
erhalten. Round-Trip (uasset→json→uasset→json) verlustfrei bestätigt.

**Toolchain (Windows):** repak 0.2.3, UAssetGUI v1.1.0, `Mappings.usmap`
(PalworldModding/UsefulFiles). Spiel: BuildID 24466863, Pak klassisch V11,
unverschlüsselt, Oodle. Pipeline:

```
repak unpack Pal-LinuxServer.pak -i .../DT_PalDropItem(_Common).uasset/.uexp
UAssetGUI tojson  <uasset> <json> VER_UE5_1 Mappings.usmap
python scripts/transform.py <json> <patched.json>
UAssetGUI fromjson <patched.json> <uasset> Mappings.usmap
repak pack build/AlphaDrops zzz_AlphaDrops_P.pak --version V11 --mount-point ../../../
```

**Artefakt:** `zzz_AlphaDrops_P.pak` (~2,7 MB). **Gate BESTANDEN (2026-07-30):**
Pak in `Paks/` neben `Pal-LinuxServer.pak` gelegt, `docker restart`, In-Game am
Feld-Alpha bestätigt — der native Linux-Server mountet klassische Override-Paks.

**Rebuild nach Spiel-Update:** neue `Pal-LinuxServer.pak` (+ ggf. `Mappings.usmap`)
nach `work\` ziehen, dann `pwsh scripts/build.ps1` — erzeugt die fertige Pak neu.

## Offene Fragen / Risiken

1. ~~Lädt die native Linux-Binary Override-Paks?~~ **Gelöst 2026-07-30: Ja** —
   klassische Paks aus `Paks/` werden gemountet, In-Game verifiziert.
2. `usmap`-Versions-Match (Phase 0) — sonst Parse-Fehler.
3. Exaktes Row-Naming & Alpha → Normal-Mapping (Phase 0).
4. Schlachten vs. Kill-Drops evtl. andere Tabelle (Phase 0).
