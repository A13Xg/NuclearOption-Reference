# Block 1 Editor Saves

All saved by the Mission Editor immediately after creating a new mission, then exited.

| File | New-mission option | Result |
|---|---|---|
| Heartland-both-factions.json | Heartland, both factions available | Reference blank mission |
| Heartland-Boscali.json | only Boscali available | differs from the above in exactly one field: `factions[1].preventJoin` (Primeva) false -> true |
| Heartland-Primeva.json | only Primeva available | differs from the above in exactly one field: `factions[0].preventJoin` (Boscali) false -> true |
| Heartland-SinglePlayer.json | Single Player only | differs in exactly one field: `missionSettings.playerMode` `"SingleAndMultiplayer"` -> `"Singleplayer"` |
| Heartland-Multiplayer.json | Multiplayer only | differs in exactly one field: `missionSettings.playerMode` `"SingleAndMultiplayer"` -> `"Multiplayer"` |

Conclusions: the factions array always contains both Boscali and Primeva. A faction marked unavailable in the new-mission dialog has `preventJoin: true`. Ignus Archipelago's blank mission differs from Heartland's only in `MapKey.Path` (`Terrain_naval`).

New-mission dialog (reported): Name; Player Mode (Single Player, Multiplayer, both default on); Joinable Factions (Boscali, Primeva, both default on); Map (Heartland or Ignus, one only).
The dialog does not allow unchecking both player modes, and does not allow unchecking both factions: at least one of each must stay selected.

## Restriction-Test (restrictions set on both factions)
Differs from the blank both-factions mission only by a new `restrictions` object on each faction: `{ "aircraft": [...], "weapons": [...] }`.

| Faction | UI selection (reported) | Saved key |
|---|---|---|
| Boscali | SAH-46 Chicane | aircraft: AttackHelo1 |
| Boscali | KR-67 Ifrit | aircraft: Multirole1 |
| Boscali | GPO-500 | weapons: bomb_500_single |
| Boscali | PAB-125 | weapons: bomb_125_single |
| Primeva | EW-25 Medusa | aircraft: EW1 |
| Primeva | VL-49 Tarantula | aircraft: QuadVTOL1 |
| Primeva | GPO-N (1.5kt) | weapons: nuclearBomb1_internal |
| Primeva | ARAD-116 | weapons: ARM1_single |

Reported: the weapons list has many entries for what looks like the same weapon, for example GPO-500_internal, GPO-500_external, GPO-500_double, GPO-500_single.
