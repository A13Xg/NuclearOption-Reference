# Session 18: SpawnUnit for a ship and a container (headless, 2026-10-12)

## Question

Does a `SpawnUnit` outcome work for a ship and for a container (`unk.spawn-ships`)?

## Setup

One mission. A Boscali Destroyer1 (`S1`, open water) and a FuelContainer1 (`C1`, flat land) are in the mission but not at the start. A `WaitSeconds` objective at 20 s fired one `SpawnUnit` outcome naming both. The mission ended at 60 s with Victory, loaded without exceptions and had no player-aircraft altitude-drop warning.

## Observations

- The Destroyer1 appeared at 21.4 s on the replay clock (the 20 s timer plus about 1 s) and stayed where it was placed (speed 0 to the end).
- The container cannot be seen: replays do not record containers. The log shows no exception, which does not show that it was spawned.

## Finding and limits

`SpawnUnit` works for a ship. Whether it works for a container is not shown by this run; a different observation than the replay would be needed (`unk.spawn-ships`, now about containers only).

Structured observations are in `results.json`; the plan, run record, replay and log are retained with this session and in the evidence archive.
