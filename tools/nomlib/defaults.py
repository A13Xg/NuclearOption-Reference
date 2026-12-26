"""Design numbers: the values the tools assume where the game's files give none. Each says what it is and where it comes from.

    game fact     a value read from the game's own files (none here: those live in catalog/catalog.json and registries/airbases.json)
    measurement   a value measured in play or in replays, with where it was measured
    design default   a choice made for this repository; change it here and the tools follow

Every module that uses one of these imports it from here, so there is one place to read and change them.
"""

# ---- playability estimates (nomlib/analysis.py) ------------------------------------------------------------------------------------------------
ATTACK_AGL_M = 300.0
# design default: the height above the targets of the player's attack run, used by the difficulty rating to ask which air defence reaches the attacker.
# Not measured; a run flown lower or higher meets other weapons (each weapon's target altitude band is a game fact in the catalog).
# Since December 2026 it is the fallback: the difficulty rating uses the player's declared start height above the ground (`agl`, or `alt` less the
# ground) when the player starts in the air.

SAM_MAST_M = 3.0
# design default: the height above its position from which an air-defence unit sees, for the sight lines of the difficulty rating and the way-in
# estimate (nomlib/analysis.py sight_line) over the game terrain (tools/terrain.py). Not a game value: the game's sensor positions are not in the catalog.

CRUISE_MS = 150.0
# design default: the player's speed (m/s) on the way back to rearm and out again, used by the turnaround estimate. Not measured.

TURN_GROUND_S = 300.0
# design default (owner, 2026-12-09): five minutes for the approach, landing, taxi to the rearm point, rearming, taxi and take-off at a rearm point.
# Measurement for comparison: about 105 s on the ground at Maris Airport in play; the default leaves room for the approach and the taxi.
# Was 180 s until December 2026.

STRIKE_SLACK_S = 15.0
# design default: how much too early a scripted strike report may come before the `strike-report` finding names it. The estimate has everyone fly
# straight at the speed they start with, so a few seconds mean nothing. Not measured.

# ---- the compiler (nomlib/compile.py) ---------------------------------------------------------------------------------------------------------
AIR_START_AGL_M = 5000.0
# design default (owner decision, 2026-12-09): an aircraft spawned in the air with neither alt nor agl starts this many metres above the ground,
# and the build says so. Not tuned in play; revisit if play shows aircraft crashing or ignoring their objectives.

MAX_EVENT_S = 12 * 3600.0
# design default (owner, 2026-12-13): the latest time, in seconds, a `seconds` trigger or an end's `delay` may name. Twelve hours is far past any
# mission; a larger number is a typo (1e9, a value in milliseconds) and the compiler refuses it.

AVOID_M = 1000.0
# design default: how far an `auto` site (and a `compose.py sites` site) keeps from each unit, group or event point named in `avoid`, unless
# `avoid_m` says otherwise. The same distance as auto's airbase_clear default. Not a game value.

# ---- playability (nomlib/analysis.py) --------------------------------------------------------------------------------------------------------------
ALLY_EYE_M = 8.0
# design default: the lowest height above its position from which a friendly unit's weapons see, for the `allies` finding; a taller unit sees from
# half its catalog height (a Hyperion carrier, 48 m, from 24 m: its 30 mm guns shot targets 3.3 km inland over a 20 m shore in playtest_s2). Not a game value.

DENSE_SAM_M = 5000.0
DENSE_SAM_COUNT = 3
# design defaults: enemy SAMs (owner, 2026-12-13: "densely packed (within 5 km)") count as one dense group when each stands within DENSE_SAM_M of
# another, and a group of DENSE_SAM_COUNT or more is reported (`sam-density`), as is any SAM inside a built-up area: they cover each other's
# airspace, so more of the player's guided rounds are shot down, whatever the targets' armour (facts combat.point-defence, sam.ir-sam-in-town-short).
# Not measured in play.

# ---- routes (nomlib/compile.py) ----------------------------------------------------------------------------------------------------------------
ROUTE_PACE = 0.75
# design default: a route with `pace: "drive"` is timed at this fraction of the vehicle's top speed in the catalog. Played: from standing, an MBT1
# covered 1.2 km legs in about 81 s (0.79 of its 18.6 m/s) and a Linebreaker APC in about 76 s (0.82 of 19.4 m/s) (fact ai.route-after-built).
# Slower than played, so a vehicle reaches each point a little before it is sent on (a short stop) rather than being sent on early, which cuts the
# corner towards the next point (the game replaces a destination at once).

# ---- compose front (tools/compose.py) ---------------------------------------------------------------------------------------------------------
FRONT_AIR = (("Fighter1", 4), ("Multirole1", 3), ("CAS1", 3), ("AttackHelo1", 2))
# design default: the aircraft and counts `compose front` puts in a faction's supplies (the AI chooses which to fly). The game's faction definitions
# give no aircraft mix; front() drops a type the game's own missions never give that faction (registries/faction-use.json). The ground mix is not a
# default: it is the faction's own platoons from the game's files.

# ---- mission length (tools/timeplan.py) ---------------------------------------------------------------------------------------------------------
TASK_SETUP_S = 60.0
TASK_S = {"ground": 25.0, "air_defence": 45.0, "ship": 90.0, "aircraft": 60.0, "spot": 45.0, "captured": 150.0, "reached": 30.0, "near_units": 60.0, "other": 60.0}
TAKEOFF_S = 180.0
KILLS_PER_SORTIE = 12
# design defaults: the seconds one objective takes to find and line up, then per unit destroyed or spotted, base captured (the assault team has to land
# and take it) or place reached; the seconds from a ground start to being on the way; the units one load of weapons deals with before a trip to rearm.
# Not measured one by one. Checked against three flights of a five-contract, nine-phase mission: 31 and 34 min to finish with friendly aircraft doing
# much of the work, and 44 min for seven of its jobs with almost none, two contracts still open.

LIMIT_BASE_S = 600.0
LIMIT_FACTOR = 1.25
OPTIONAL_SHARE = 0.4
LIMIT_MIN_S, LIMIT_MAX_S, LIMIT_STEP_S = 900.0, 7200.0, 300.0
# design defaults (owner, 2026-12-26): the time limit is LIMIT_BASE_S plus the estimated flying times LIMIT_FACTOR plus this share of the optional work, in steps of five
# minutes. The factor is set by that same mission, which the owner calls medium to long and flew in 34 min: it gets that plus an hour, 95 min. Shorter and
# longer missions scale from it, from 15 min to two hours.

PLAN_SHARE = 0.85
LENGTH_WARN = (0.6, 1.5)
# design defaults: the last required objective is planned at this share of the time there is, which leaves room for the way home; a limit outside this
# range of the one that fits is reported (`length`).
