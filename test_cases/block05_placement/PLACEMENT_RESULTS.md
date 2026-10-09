# Block 5 Placement Test (test_15_placement, Terrain1): results

Replay read with tools/check_placement.py; heights from world/terrain.

## Vehicles
- Placed 3 m above the heightmap, 10 types x 5 flat sites: final altitude minus heightmap is +1.2 to +2.4 m (median about +2), i.e. vehicles come to rest about 2 m above the heightmap (the heightmap reads about 2-3 m below the true surface).
- Exceptions: at the least flat site (31500, -29000; 4.7 m relief) 3 of 10 vehicles (6x6_1_AA, UGV1_grenade, AFV8_APC) fell 174-206 m below the heightmap height (final altitude -4, 2 and 26 m). One HLT-R at another site (-19940, -19030) was destroyed at 148 s, long after it had settled; the cause is not known.
- Placed below the heightmap (-3, -10, -30 m): all fell through the ground, ending 100-130 m lower (altitude 16-40 m) within about 5 s. Even -3 m is not recovered.
- Placed above (+30 m, +100 m): fell and settled at heightmap +1 m; a 100 m fall was survived (not destroyed).
## Ships (patrol boat and destroyer, coast crossing near x=6310 / 6970)
- In water the ships settled at their own waterline whatever the placed height (patrol boat 2.6-2.8 m, destroyer 7.5 m with y=3).
- Destroyer placed 30 m offshore (heightmap -200 there) was destroyed at 5.9 s; destroyers placed on land at +30 to +1000 m were destroyed between 3.4 and 26.8 s. A patrol boat on land survived at least 2-145 s (last recorded 2.0-145.9 s).
## Aircraft
- Fighter1 AI aircraft at +300, +100, +30, +5 and -10 m above ground all climbed and were destroyed within 0.8 s of each other at 18.2-19.0 s, independent of height; the same 18-19 s pattern appeared in the identity tests. Cause unknown (AI aircraft without orders), not a placement effect.
- Ground starts: Fighter1 at +1.5 m stayed in place; UtilityHelo1 at +0.5 m settled at 142.4 m (terrain 141.0).
