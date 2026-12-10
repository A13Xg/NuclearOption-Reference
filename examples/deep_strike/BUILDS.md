# Deep Strike builds

A replay is named after the mission folder, so each flown change is installed as `deep_strike_b<N>`. Raise `BUILD` in `generate_spec.py`, build and install under that name. Replays recorded before this file were all named `deep_strike`; they are matched to a build by install time (the mission file's modified time, and the `logs` folder of the local export), so those rows are inferred.

| Build | What it was | Replays (start time, 2026-10-24) |
|---|---|---|
| b1 | Chained: blind the picket, break the belt, then the headquarters; relief column and fighters dispatched when the picket fell | 15-35-35, 15-38-45, 15-39-50, 15-41-36, 15-43-53, 15-45-14, 15-48-34, 15-52-25 (inferred) |
| b2 | Headquarters open from the start; picket and belt optional; fighters and column dispatched on a 240 s timer. Core still had a Boltstrike and two Anvil guns, which shoot down missiles | 15-56-41, 15-59-50, 16-04-16 (inferred; the b3 file was written at 16:05:31) |
| b3 | Core is three Linebreaker infrared SAMs, which do not shoot down missiles, so rounds fired at the headquarters arrive | 16-08-24 (named `deep_strike`; the old folder was overwritten with the b3 content at 16:05:31). Later runs: `deep_strike_b3` |

What the recordings of b1 and b2 showed (`deep_strike`, 10 runs): a StratoLance launch at 26-31 s in every run; ARMs fired from 36 km mostly ended 3-12 km short of the radar; no run put a round on the headquarters; one death in the first nine, a second at 191 s in 16-04-16.

b3 result (16-08-24): the Linebreaker core did not help. Every weapon fired ended in the air, 0.5-6.7 km above the ground, within 84-367 m of a StratoLance missile at that second; the StratoLance belt, 4-5 km from the headquarters and 50 km in range, shoots down the player's rounds wherever they are in its range, and the PLAYABILITY point-defence list (which tests line of sight to the target) did not count it.

| b4 | No StratoLance, Boltstrike or Anvil anywhere (they intercept): the belt is a Linebreaker SAM and an AFV6 AT per position, the core three Linebreakers. The timer objectives "Dispatch" and "Relief arrives" are hidden (a visible timer objective has no target, so the map showed a marker with nothing at it). | `deep_strike_b4` |
| b5 | Same defences as b4. Loadout: 6 AGM-68 (both bays and the inner pylons) and one ARM mount, instead of 2 AGM-68, 2 bombs and 2 ARM mounts. AGM-48 is not offered on the Ifrit. | `deep_strike_b5` |


## column_hunt

| Build | What it was |
|---|---|
| b1 | Column of 4 Linebreaker IFV with 2 Linebreaker SAM escort, 21 km planned road to the HQ, umbrella at the road end, fighters at 300 s, 6 AGM-68. Player found the column too late: sight 3.5 km, escort missiles 10 km. |
| b2 | Same, plus RevealUnit on the column and escort at the start and every 30 s (whether the marker follows a moving unit is unknown). |
| b6 | Same as b5, plus a hidden "Intel" event at 3 s that reveals the picket, belt, core and headquarters on the player's map (RevealUnit). Asked for after b5: targets were too hard to find before they fired. | `deep_strike_b6` |
