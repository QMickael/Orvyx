# The game engine

"Run game" (F5) opens the project in a pyglet window. "Run from this scene"
(Shift+F5, in ScenEd) opens it directly in the scene shown, without the title
menu; `orvyx run PROJECT --scene scenes/house.scene` does the same.

The engine reads what the editors produced: there is nothing to program to
see a character walk, talk or go through a door. This page says what it
reads and where to set it.

!!! note "Names in the files"
    The engine's keywords (tags such as `joueur`, map properties such as
    `cible`, the names of actions and conditions) are written as they are,
    whatever the language of the editor or of the game. The demos and many
    examples use French names (`Pont`, `ancien`, `pieces`…): they are just
    names chosen by the project.

## Who is who {#qui-est-qui}

| Role | How the engine recognizes it (ScenEd) |
|---|---|
| Player | "Player Controller" component, or tag `joueur` / `player` |
| NPC | tag `pnj` / `npc`, or "Brain" component without an enemy tag |
| Enemy | tag `ennemi` / `enemy` |
| Object | entity with a Sprite, with none of the roles above (chest, scenery) |

The player moves with the arrow keys, ZQSD, WASD or a gamepad, at the speed
of its "Player Controller". An "Animation" animates it; a main "Camera"
follows it.

### Platformer {#jeu-de-plateforme}

When the project turns on **gravity** (launcher or **Game → Game Settings**)
and the player has a non-static "Rigid Body", it is controlled as in a
platformer: the arrows only set its run, gravity makes it fall, and the
`jump` action (Space, A) makes it jump. In its "Player Controller":

- **Jump height**: in pixels (72 by default), whatever the gravity;
- **Jumps in the air**: 1 for a double jump, 0 by default.

The jump is forgiving, as in most games of the genre: it still goes off a
tenth of a second after leaving a ledge, and a press just before landing
jumps on landing. Releasing the key while rising gives a shorter jump. The
ground is anything it stands on: the map's walls (collision layer) and other
bodies. Giving the player zero "Friction" keeps it from sticking to walls.

The animation plays `jump` when rising and `fall` when falling, if the sheet
has them (otherwise `walk` or `idle`).

**Stomping an enemy**: a player who lands on an enemy that has Health takes
**Damage when landing on an enemy** points from it (1 by default) and
bounces, without being hurt by its contact damage. At 0, the enemy hurts it
as usual. The engine publishes `health.stomp` (player, enemy).

Walls the map marks as `traversable` are platforms you can go through from
below (see [Walls, areas and doors](#murs-zones-et-portes-tilemaped)).

### Moving platforms {#plateformes-mobiles}

The **Moving platform** component makes an entity go back and forth by
itself, without a script:

- **Path**: a polygon of the map (its vertices in order), or points named
  "Trajet 1", "Trajet 2"… (the field is then "Trajet"), like the AI's patrol.
  It starts from its position and goes to the first point;
- without a path, **Distance X** and **Distance Y**: it goes from its
  position to that distance, then comes back;
- **Speed** in pixels per second, **Pause** at each end;
- **At the end**: come back along the same path, start again from the
  beginning, stop or disappear;
- **Actions at the end of the path**: run once it has arrived for good
  (stop, disappear); a tower defense enemy makes you lose a life there.

With a collider ("Box collider", without a "Rigid Body" or with a static
body), it is a moving wall: the player standing on it is carried along,
whether it goes sideways, up or down. Its child entities (its image) follow
it. [Checking the project](editeur.md#verifier-le-projet) reports a path that
cannot be found in the maps.

### The "Hop Hop" demo {#la-demo-hop-hop}

Orvyx comes with a platformer demo, in the `orvyx/examples/platformer`
folder of the installed package: three levels, a title menu, a HUD that
counts coins (`menus/hud.json`) and a victory screen (`menus/victory.json`).
It has everything above: jumping, pass-through planks, moving platforms
(including a lift), spikes, pits, checkpoint flags, slimes to stomp, coins and
hearts. Open it in the editor to see how it is made, or copy it to start from
it.

Its levels are described as text, with the bricks of the **Platformer**
template (module `orvyx.core.platformer_template`): one character per cell
(`#` ground, `=` plank, `^` spikes, `o` coin, `E` slime, `M` moving platform,
`C` flag, `D` door, `P` start). The same function writes the first level of a
new Platformer project.

## Animations {#animations}

The **Animation** component chooses the image shown for an entity according
to what it does (`idle` standing still, `walk` walking, `attack` attacking,
`jump` and `fall` in the air in a [platformer](#jeu-de-plateforme), `death`
played once by its body when it dies, see [Dying](#mourir)) and the direction
it faces (`down`, `left`, `right`, `up`). The player and AI-driven entities do
this by themselves. Its **sheet** is:

- a `.oanim` file, made in SpritEd's **Animations** panel: free cutting,
  frames and duration of each per direction, looping or not;
- or an image cut into **columns** × **rows** (one row per direction), with
  the list of each animation's columns and a rate in frames per second.

**Eight directions**: a sheet can also have the diagonals `down_left`,
`down_right`, `up_left` and `up_right` (in "Row directions", for example
`down,down_left,left,up_left,up,up_right,right,down_right`). When walking,
the direction then comes from the movement **on screen**: the diagonal if
the sheet has it, otherwise the nearest of the four. When stopped, the image
keeps the direction of its last step.

## Camera {#camera}

The main camera (**Camera** component with "Main camera" ticked, often placed
under the player) gives the game's view: its zoom, its background color, and
the way it follows the player:

| Setting | Effect |
|---|---|
| Follow smoothing (s) | the view catches up with the player smoothly: in that time, it covers about two thirds of the way (0.15 s by default; 0: it sticks to the player) |
| Dead zone width and height | a rectangle in the middle of the view, in world pixels, where the player moves without the view following (0: none); ScenEd draws it dotted in the camera's frame |
| Shake when the player is hit (px) | the view shakes for a quarter of a second at each hit taken (3 by default; 0: never) |
| Auto-scroll X and Y (px/s) | the view moves forward by itself at this speed, following no one, up to the edge of the map (shoot'em up, see [Shots and scrolling](#tirs-et-defilement)); 0: it follows its entity |
| Free view (arrows, screen edges) | the view follows no one: the arrows, the stick, and the mouse at the edge of the window move it (strategy game, see [Real-time strategy](#strategie-en-temps-reel)) |
| Free view speed | in screen pixels per second (480 by default); in free view, the **mouse wheel** zooms in and out around the point under the mouse, from half to double the set zoom |
| Minimap | a small map of the world at the top right (strategy game, see [Map and fog](#carte-et-brouillard)) |
| Fog of war | what the player's units and buildings do not see is hidden (see [Map and fog](#carte-et-brouillard)) |

The view never leaves the map: at the edge, it stops, and starts again as
soon as the player comes back towards the middle. A map smaller than the
view is centered. On arrival through a door and when resuming a game, the
view jumps to the player at once, while the screen is black (see [Scene
transitions](#transitions-de-scene)).

The action `{"action": "camera_shake", "intensity": 6, "duration": 0.4}`
shakes the view (`intensity` in pixels, 4 by default; `duration` in seconds,
0.3 by default): an explosion, a rockfall… A script can also call
`self.engine.camera.shake(6, 0.4)`.

### Parallax background {#fond-en-parallaxe}

An entity with a **Parallax** component is an image layer that scrolls more
slowly than the world when the camera moves: a fixed sky, slow mountains,
slightly faster hills. The **Platformer** project template has two: a sky
with clouds, and hills.

| Setting | Effect |
|---|---|
| Image | the layer's image (PNG, JPEG); its size is multiplied by the Transform's scale |
| Horizontal / vertical scrolling | share of the camera's movement the layer follows: 0, it stays fixed on screen (a sky); 0.5, it goes half as fast as the world; 1, like the world; more than 1, faster (a foreground) |
| Repeat horizontally / vertically | the image repeats to cover the whole view, without a gap between two copies |
| Offset X / Y | shifts the layer relative to the entity's position |
| Drift (px/s) | continuous scrolling, even when the camera does not move: passing clouds (drift stops when the game is paused) |
| Depth | order of the layers: larger, further back |
| In front of the scene | the layer goes in front of the characters (foreground foliage); otherwise, it is behind the map |
| Opacity | from 0 to 1 |

**Placement**: when the view shows the top-left corner of the level, the
layer is where the entity is placed in ScenEd (the image's top-left corner at
the entity's position); after that, it slides with the camera according to
its factor. ScenEd shows the layers in the scene, as at the start of the game
when the view is centered on the scene; moving the view makes them slide as
in the game.

![The Platformer template's sky and hills in ScenEd](images/parallaxe-scened.png)

## NPC and enemy behaviors {#comportements-des-pnj-et-des-ennemis}

The **Brain** component makes an entity act without a script. You choose its
behavior in the inspector:

| Behavior | What it does |
|---|---|
| Stay still | nothing |
| Wander | goes to a random point of its **wander area** (a map object, named in the field), otherwise of a circle of **wander radius** around its post; stops for **Pause** seconds, starts again |
| Patrol | follows the **patrol path**: a polygon of the map (its vertices in order), or points named "Ronde 1", "Ronde 2"… (the field is then "Ronde"); pauses at each point |
| Back and forth | walks straight ahead (to the right, or to the left if it faces left) and turns around against a wall, another entity or, in a platformer, at the edge of a drop |
| Chase the player | when it sees the player (closer than **Sight range**, with no wall between them), runs towards them; gives up when they are further than **Gives up beyond** |
| Flee the player | when it sees the player, runs away up to **Gives up beyond** |
| Return to post | goes back to its starting position and stays there |

**When calm** says what an entity that chases or flees does when the player
is out of sight: stay still, wander, patrol, go back and forth or return to
its post. It walks at **Speed** and runs at **Run speed** (pixels per
second). **Mirror to the left** flips its image when it goes left (an image
drawn facing right).

Walls are avoided in two ways:

- **Pathfinding**: when a wall cuts the straight line to its goal (the player
  it chases, its post, the next point of its patrol or wandering), the entity
  computes a path around it (an A\* on a grid taken from the maps' walls).
  **Pathfinding cell** sets the size of the cells (8 pixels by default):
  smaller, the entity gets through narrower corridors, but the computation
  takes longer; 0 turns it off. A cell is free only if the entity's collider
  fits in it without touching a wall. The path is recomputed when the player
  moves more than two cells away from the goal.
- **Avoidance**: at each step, the entity looks ahead and takes the free
  direction closest to the one it wanted. That is how it gets past other
  entities, and what it does when no path exists (the player is locked in,
  for example).

With a "Rigid Body" and a collider, physics also stops it against walls,
like the player. During a dialogue with it, it stops.

**In a platformer** (project gravity, non-static "Rigid Body"), the entity
falls and stays on the ground: it only aims at the horizontal position of its
goal (the player, its post, a point of its patrol), without pathfinding, and
stops against a wall. **Turn around at the edge** (ticked by default) stops
it at the edge of a platform instead of letting it fall; "Back and forth"
turns around there, like enemies pacing a platform.

To see what each AI is thinking, run the game with the environment variable
`ORVYX_DEBUG=ai`: its state is written above it and the path it follows is
drawn in blue dots.

In the demo, the forest wolf ("Tanière du loup") wanders, chases the hero who
comes close, and gives up when the hero moves away.

### States and transitions {#etats-et-transitions}

A Brain can also switch from one behavior to another: it is a **state
machine**, drawn in ScenEd's **AI states** panel (below the view, when the
chosen entity has a Brain; **View → AI states** reopens it). The graph is
[LogicEd](editeur.md#logiced)'s: one node per state, its entry and exit
actions as nodes below it, its transitions as links (wheel: zoom; middle
button or ++space++: move the view).

- **＋ State** adds a state; each has a **name** and a **behavior** (those of
  the table above). Its settings (speed, sight range, patrol path…) are the
  component's as long as they are left empty. **Look at the player**: still,
  it turns towards the player it sees.
- The state marked ▶ is the starting one (▶ button: the chosen state becomes
  it).
- A **transition** leads from one state to another when its condition is
  true: dragging a state's **+** to another's input creates it, or **＋**
  below the list of transitions; dragging a transition's output ("→ Halte")
  to another state redirects it; a click on a link chooses it. The condition
  is chosen from a list: the player is near or far (pixels), in sight, the
  entity's health drops below a percentage, a time spent in the state
  (seconds), a published event (for example `dialog.ended`, the end of a
  dialogue with it), a game or character variable… Transitions are tried in
  the order of the list.
- **On entry** and **On exit**: actions (the same as for areas and
  dialogues, see [Actions without scripts](#actions-sans-script)), for
  example playing a sound or changing a variable. They are chained as nodes
  below the state; a click on one chooses it in the list, where it is set.

A state no transition reaches has a yellow border and is flagged above the
graph. Everything can be undone (++ctrl+z++).

**View → Show AI states in game**: the game run from the editor writes above
each entity the state it is in (or, without states, what it is doing).

In the demo, the **bridge guard** stays at his post as long as you do not
have the elder's permission; once moved aside, he patrols the village road
(points "Ronde du garde 1", "2", "3" of the map), stops and turns towards the
hero who comes close — you can talk to him — then resumes his patrol when the
hero moves away. His three states:

| State | Behavior | Transition |
|---|---|---|
| ▶ Au poste (at post) | Stay still, look at the player | to Ronde when its `ecarte` variable is true |
| Ronde (patrol) | Patrol ("Ronde du garde") | to Halte when the player is closer than 40 px |
| Halte (halt) | Stay still, look at the player | to Ronde when the player is further than 56 px |

In the scene file, these are the component's `states` and `start`
properties:

```json
{"start": "Ronde", "states": [
  {"name": "Ronde", "behaviour": "patrol", "path": "Ronde du garde",
   "transitions": [{"to": "Halte", "when": {"check": "player_near", "distance": 40}}]},
  {"name": "Halte", "behaviour": "idle", "look": true,
   "enter": [{"action": "sound", "path": "assets/sounds/halte.wav"}],
   "transitions": [{"to": "Ronde", "when": {"check": "player_far", "distance": 56}}]}]}
```

## Health and damage {#vie-et-degats}

An entity has health with the **Health** component (current and maximum
health; the player's bar is at the top left of the screen). It loses some on
contact with an entity that has the **Contact damage** component (`Damage`):

| Setting | Default | Effect |
|---|---|---|
| Damage (`amount`) | 1 | health points taken at each hit |
| Hurts (`target`) | the player | `player`, `enemies` (entities tagged `ennemi`) or `all` |
| Reach (`reach`) | 10 px | maximum gap between the two colliders |
| Cooldown (`cooldown`) | 1 s | at most one hit per cooldown, for each victim |
| Knockback (`knockback`) | 140 px/s | the victim is pushed back (it needs a `RigidBody`); walls stop it |

After a hit, the victim is **invulnerable** for a short while ("Invulnerable
after a hit" setting of its Health, 0.6 s by default) and **blinks** ("Blink
when hit"). At 0, it is dead: it takes no more hits and hurts no one.

Without a component: the `damage` and `heal` actions (see [Actions without
scripts](#actions-sans-script)), for example a spring that heals, in an
area's `action` property:

```json
[{"action": "heal"}, {"action": "sound", "path": "assets/sounds/confirm.wav"}]
```

### Attacking {#attaquer}

The **Attack** component (`Attack`) hits a box in front of the entity, in
the direction it faces: **Range in front** (14 px by default) by **Width**
(16 px), starting from the edge of its collider. The player attacks with
**J** or **C** on the keyboard, the gamepad's **X** button (`attack` input
action); not during a dialogue. Each target hit (**Hurts** setting: enemies
by default) loses **Damage** points and is knocked back; a burst of particles
(**Effect**, sparks by default) marks the hit. **Cooldown** (0.4 s) separates
two attacks. If the entity's Animation has **Attack frames**, they play
during the hit.

For a fighting game (beat'em up), a few more settings:

- **Stuns for** (0.2 s): the target hit neither moves nor attacks, and plays
  its **Hurt frames** if it has any;
- **Wind-up**: the hit goes off after this time (the attack frames are
  already playing); a hit taken in the meantime cancels it. Useful so that an
  enemy's blows can be seen coming;
- **Hits in a combo**: attacks chained without waiting form a combo (2nd
  hit, 3rd hit: **Second attack frames**, **Third attack frames**). The
  first hits barely push back, so that the target stays in reach; the last
  adds **Extra damage of the last hit** and pushes twice as far;
- **Camera shake on hit**: the camera shakes by these pixels when the hit
  lands.

A **Steady** entity (setting of its Health, for a boss) is neither stunned
nor interrupted in its wind-up by hits, and barely moves back: you have to
block its blows (guard) instead of preventing them.

**An enemy that hits**: give it an Attack that hurts the player and a Brain
that chases them. Instead of running into the player, it places itself next
to them, at their height, faces them and hits at the end of each cooldown.
The **Attack** action (`attack`) makes an entity hit from a Brain state or a
graph.

**Guard**: tick **Can guard** in the Player Controller. While holding **V**,
**H** or the **RB** button (`guard` input action), the player stops
(**Guard frames**) and blows coming from the front do not hurt them: they
only move back a little.

**Left or right only**: an entity whose sheet only has the `right,left`
directions (or whose Brain flips the image) only faces sideways; going up or
down does not turn it. This is the case for the characters of a beat'em up,
who move on a floor seen at an angle.

### Dying {#mourir}

At 0, the entity is dead: it takes no more hits and hurts no one. What its
Health sets:

- **Effect at death**: a burst of particles (dust by default);
- **Actions at death**: [actions](#actions-sans-script) (`"self"`: the dead
  entity), for example counting the wolves driven off:
  `{"action": "add", "var": "loups_chasses"}`;
- **Disappears at death** (ticked by default): it leaves the game; it comes
  back when the scene is reloaded.
- **Remains image**: an image left in its place, placed like its Sprite (same
  scale, same feet): the ruin of a destroyed building. Make it the same width
  and with the same bottom as the building's image: SpritEd makes it for you
  (Image → **Make ruins…**);
- **Remains stay (s)** (4 by default): how long these remains last. Without a
  remains image, if its [Animation](#animations) has **Death frames**, its
  body is what stays: it plays the death once (the last frame stays, lying
  down for example). In both cases, they fade out during the last second.
  The entity itself has already left the game: bodies and ruins cannot be
  selected, do not block the way, and the fog hides them like the entity
  they were. 0: nothing stays.

If its Brain has a state named "Mort" (or "dead"), it goes into it instead of
disappearing. The player stays: the [defeat menu](#menus) opens.

A script uses it too: `engine.health.hit(entity, 2)`,
`engine.health.heal(entity)`, `engine.health.attack(entity)`,
`engine.remove_entity(entity)`. The engine publishes `health.hit` (entity,
points lost, source), `health.healed` (entity, points given back),
`health.dead` (entity, source), `health.attack` (attacker, entities hit) and
`entity.removed` (entity). The condition `{"check": "health_below",
"percent": 30}` reads this health: a wounded wolf can switch to a "Fuite"
(flight) state of its Brain.

### Effects {#effets}

An **effect** lasts a few seconds on an entity (the player, an enemy):

| Effect | What it does | Default strength |
|---|---|---|
| `slow` | speed multiplied by 1 − strength | 0.5 |
| `haste` | speed multiplied by 1 + strength | 0.5 |
| `poison` | loses "strength" health points per second | 1 |
| `regen` (regeneration) | regains "strength" health points per second | 1 |
| `stun` | neither moves nor attacks | — |

Speed counts for the player, characters and enemies, those that follow a
path (a tower defense) and vehicles. Poison does not make invulnerable and
can kill. An effect applied again is extended (the longest duration and the
greatest strength win). A **steady** boss is not stunned. The entity takes on
a tint (blue when slowed, green when poisoned…), then gets its own back.

An effect is given:

- **by hurting**: the **Inflicted effect** component (`Afflict`: effect,
  duration, strength — 0 for the default one —, chance from 0 to 1) gives it
  to whomever the entity hurts, on contact (Contact damage), with its blows
  (Attack) or its projectiles (Shooter). A spider poisons, a frost tower
  slows, a hammer stuns;
- by the **`effect`** action (`{"action": "effect", "kind": "haste",
  "duration": 5}`, on the player by default, `entity` for another one): a
  speed potion, a regenerating spring. **`cure`** removes an effect
  (`kind`), or all of them: an antidote;
- by a script: `engine.effects.apply(entity, "poison", 3)`,
  `engine.effects.cure(entity)`, `engine.effects.has(entity, "slow")`.

The test `{"check": "has_effect", "kind": "poison"}` says whether the player
(or `entity`) has the effect; without `kind`, whether they have any. The
engine publishes `effect.started` and `effect.ended` (entity, effect).
Unknown effects in an action: reported by [checking the
project](editeur.md#verifier-le-projet).

### Score and high scores {#score-et-meilleurs-scores}

The **score** is the game variable `score` (`{score}` in a HUD):

- a defeated entity is worth the **Points** of its Health (0 by default; the
  player is worth nothing);
- the `score` action adds some (`{"action": "score", "points": 50}`, or takes
  some away with a negative number, without going below 0); `add` on the
  variable works too;
- a script: `engine.score.add(50)`.

The **high score table** keeps the 10 best, with their date, in
`scores.json`, in the player's folder (next to their [settings](#menus)): it
survives a new game and restarting the game. The score goes in by itself when
the `defeat` or `victory` menu opens (if the game has a `score` variable), or
through the `record_score` action (`board`: one table per game mode, `main`
by default). The same game only goes in once.

Variables kept up to date, for the HUD and the menus:

- `meilleur_score`: the best in the table, or the current score as soon as it
  beats it (the "HI-SCORE" of arcade games);
- `nouveau_record`: true if the last recorded score beats the table
  (`new_record` test);
- `classement`: its place in the table (0: it did not get in).

The engine's defeat menu shows the score and a new record when there is one.
The `scores` menu shows the table (the last recorded score in color); the
engine's title menu leads to it through "High scores" as soon as it is not
empty (`has_scores` test). A script reads the table with
`engine.score.table()` and `engine.score.best()`, and empties it with
`engine.score.clear()`. The engine publishes `score.changed` (score) and
`score.recorded` (score, place, table).

### Arenas and enemy waves {#arenes-et-vagues-dennemis}

In a beat'em up, the player moves forward until a gang stops them: the
screen locks, enemies arrive in waves, and you move on when they are all
down. To do it without a script:

1. In the map, draw an area with the `arene` (or `arena`) property ticked:
   the **arena**. Optional: the `fin` (or `on_clear`) property, actions in
   JSON to run when it opens (a "GO" arrow, a sound, a variable).
2. Give the arena's enemies the **Enemy wave** component (`Wave`): **Arena
   area** (its name), **Wave** (1, 2, 3…), **Delay after the start of the
   wave**, and where it **Arrives** from: in its place, or from the left or
   right edge of the screen (at its height).

These enemies do not enter the game when the scene loads. When the player
enters the arena (and the view fits entirely inside it, so that the camera
does not jump), it closes: the camera no longer leaves the arena, invisible
walls keep everyone between its edges, and the first wave arrives. When its
enemies are all defeated, the next wave arrives; after the last one, the
arena opens. Enemies defeated for good do not come back: a cleared arena no
longer closes. Events: `arena.started`, `wave.started` (arena, number),
`wave.spawned` (entity), `arena.cleared`. [Checking the
project](editeur.md#verifier-le-projet) reports an arena that cannot be found.

For a **boss's health**, add to the HUD (`menus/hud.json`) a `bar` element
that carries its name: it only appears with the boss (see [Your own
menus](#menus-a-soi)). For a **score**, the actions at an enemy's death are
enough: `{"action": "add", "var": "score", "value": 100}`, and `{score}` in a
HUD text.

The entities' images are sorted by depth: the one lower on screen goes in
front. An **On the ground** image (Sprite setting: a slab, a rug, a puddle)
is drawn beneath all the others, just above the map.

A script can also bring an entity in during the game:
`engine.add_entity(entity)` (reinforcements, a projectile). It is handled
like those of the scene: image and animation, body, Brain, health, damage,
attack, shooting, pickup, moving platform, graph, script, particles.

### The "Baston !" demo {#la-demo-baston}

Orvyx comes with a beat'em up demo, in the `orvyx/examples/brawler` folder
of the installed package: a street, three arenas and their waves, three kinds
of enemies and a boss. Everything is made with the engine's components,
without scripts:

- the hero: Player Controller with guard, a three-hit combo Attack, Health, a
  camera that follows him;
- the **Voyou** (thug) winds up his blows (you can interrupt him); the
  **Rapide** (fast one) has a two-state Brain: he backs off when hit
  (`health.hit`), then comes back (timer); the **Boss** is steady and goes
  into "Furie" (fury) below half his health (`health_below`), faster, making
  the screen shake;
- the arenas and waves (Enemy wave component), the score (actions at death),
  "GO →" when an arena opens (a variable, and the `if` condition of a HUD
  text), the boss's health on the HUD (`bar` element).

Its images are drawn by the repository's `tools/examples/brawler.py` tool,
which also writes the map and the scene.

### Entity templates and spawners {#modeles-dentites-et-generateurs}

An **entity template** is a reusable entity, saved on its own in a
`prefabs/<name>.entity` file, with its components and child entities. In
ScenEd, right click on an entity of the hierarchy → **Save as entity
template…**. A template dragged from the Project panel into the view (or
double-clicked) places a copy there: an ordinary entity, which no longer
follows the template afterwards.

During the game, copies of a template are made to appear:

- with the `spawn` action: `{"action": "spawn", "prefab": "prefabs/gobelin.entity", "at": "Porte"}`
  (at a map object or an entity, `self` by default, shifted by `x` and `y`);
- with a **Spawner** (`Spawner`), placed where the copies should appear:

| Setting | Effect |
|---|---|
| Entity template | the template to copy |
| Starts | **with the scene**, **when it is on screen**, or **only with the `spawner` action** |
| Wave | 0: it starts according to "Starts"; 1, 2, 3…: it starts with that wave (see [Tower defense](#tower-defense)) |
| How many | number of copies (0: endless) |
| Time between two, the first after | the rate, and the delay before the first copy |
| At most at once | the spawner waits for a copy to leave before making another (0: no limit) |
| Random spread | copies appear up to this number of pixels from it |
| Actions when all are gone | when it has made everything appear and all its copies have left the game (defeated, picked up…): open a door, start the next wave |

A copy has everything the template has: an enemy with a **Moving platform**
on a path follows it from the spawner, a Shooter shoots, a script starts.
Copies are not saved in the scene. Events: `entity.spawned` (copy, spawner),
`spawner.done` (spawner). A script:
`self.engine.spawns.spawn("prefabs/gobelin.entity", x, y)`.

### Tower defense {#tower-defense}

The bricks of a tower defense, without scripts:

- **enemies**: an entity template with a Moving platform on the map's path
  (**At the end: Disappear**, **Actions at the end of the path**:
  `{"action": "add", "var": "vies", "value": -1}`), Health, and in **At
  death** the bounty: `{"action": "add", "var": "argent", "value": 5}`;
- **waves**: Spawners at the start of the path, with a **Wave** number.
  Wave 1 starts with the scene; when all the spawners of a wave are done,
  the next one starts, after its spawners' delay (time to build). The `wave`
  action starts the next one right away: a **Clickable** flag (`Clickable`,
  **Actions on click**) lets the player call a wave early. The `vague` and
  `vagues` variables are shown on the HUD; `spawner.waves_done` is published
  after the last one;
- **towers**: an entity template with a **Tower** component (`Tower`:
  **Price**, **Upgrades to** another template, **Sold** for a share of what
  it cost) and a **Shooter** with a **Range** and a **Target**;
- **spots**: an entity with a **Tower spot** (`BuildSpot`, up to four towers
  offered). A click on it opens the `build` menu (the game is paused): the
  towers and their price; on a built tower, **Upgrade** or **Sell**. The
  money is the inventory's: without enough money, it is refused;
- **defeat**: in the actions at the end of the path, after the life lost,
  `{"if": {"if": "vies", "le": 0}, "then": {"action": "open_menu", "menu": "defeat"}}`.

A left click on a **Clickable** entity runs its actions; the clickable area
is its collider, otherwise a square of **Clickable size** pixels.

The **Tower defense** template (module `orvyx.core.td_template`,
`orvyx init --template tower-defense`) describes the level as text, one
character per 16 px cell: `S` start of the road, `1` to `9` its waypoints in
order (in a straight line from one to the next), `E` the base at the end,
`o` a tower spot, `T` a tree, `F` the next-wave flag. Enemies and towers are
entity templates (`prefabs/gobelin.entity`, `prefabs/archer.entity`…): change
one, and all its copies change. Three towers are offered: the archer, the
cannon (slow, but strong) and the frost tower, which [slows](#effets) the
enemies it hits. Starting lives and money are in the `logic/partie.graph`
graph (on the Base), run again each time the scene loads; the `victory` menu
opens when the last wave is over (`waves_done` test).

### The "Les Remparts" demo {#la-demo-les-remparts}

Orvyx comes with a tower defense demo, in the
`orvyx/examples/tower_defense` folder of the installed package: two maps
made with the Tower defense template, without scripts.

- **Le gué** (the ford): an S-shaped road, four waves; when the last one is
  over, the next map (`goto` in the actions of the last wave's spawners,
  with the `waves_done` test);
- **La passe** (the pass): a long spiral road, five denser waves, then the
  victory menu.

The texts of the HUD (`hud.status`: lives, gold, wave) and of the victory are
translated into French and English. The demo is written by the repository's
`tools/examples/tower_defense.py` tool; an automatic player finishes it in
the tests (`tests/test_demo_tower_defense.py`).

### Shooting and scrolling {#tirs-et-defilement}

For a **shoot'em up** (or turrets, a boss that sprays the screen), the
**Shooter** component (`Shooter`) makes an entity fire projectiles:

| Setting | Effect |
|---|---|
| Fires | **on its own, when it is on screen** (an enemy), **while the attack key is held** (the player: J, C, X button), or **only with the `fire` action** |
| Hurts | the player, the enemies or everyone (like contact damage); never the shooter |
| Damage | health points taken per projectile |
| Image, color, size | the projectile's image, drawn facing right and turned in its direction; without an image, a square of this color; the size is its collision diameter |
| Speed, direction (°) | 0: to the right, 90: up, 180: to the left |
| Aims at its target | fires toward its target instead of the direction |
| Range | 0: it aims everywhere; otherwise, only targets closer than this distance to the muzzle, and an "on its own" shooter only fires when one of them is there (a tower) |
| Target | the nearest, the furthest along its path (of a Moving platform), the least far along, the weakest or the strongest |
| Projectiles per shot, angle between projectiles | a fan-shaped volley, centered on the direction |
| Turns at each shot (°) | the direction turns from one shot to the next: spirals |
| Time between two shots, first shot after | the rate, and the delay before the first shot |
| Shot origin X and Y | offset of the muzzle relative to the entity |
| Area damage radius | on impact, targets within this radius are hurt too (a catapult boulder); 0: the target alone |
| Damage to buildings (×) | damage to an entity that has a Building is multiplied by this (4: a siege engine) |
| Lifetime, stopped by walls, impact effect, sound | — |

A projectile disappears when it hits an entity it hurts, outside the view,
against a wall or at the end of its lifetime. They are not entities: you can
have hundreds. Events: `projectile.fired` (shooter, number),
`projectile.hit` (entity hit, shooter). A script can fire one itself:
`self.engine.projectiles.shoot(x, y, vx, vy, target="player")`.

**Scrolling** is set on the main camera (placed on its own in the scene, not
under the player): **Auto-scroll X** (or Y for vertical scrolling), in pixels
per second. The view moves forward up to the edge of the map, then publishes
`camera.scroll_end`. The `scroll` action sets it in game:
`{"action": "scroll", "x": 0}` stops it in front of a boss.

On the player, **Stays on screen** (Player Controller): they are carried by
the scrolling and do not leave the view; the arrows move them within the
screen. Give their Rigid Body a gravity of 0 (or turn off the project's
gravity).

Enemies are placed along the level with a **Moving platform** (`Mover`) with
**Waits to be on screen** ticked: they only start when the view reaches
them. **At the end: Disappear** removes them from the game at the end of
their path (a ship crossing the screen). An enemy with an "on its own"
Shooter only fires when it is on screen.

For **power-ups**, a pickup (Pickup) whose actions change the shooting:
`{"action": "shooter", "count": 3, "spread": 15}`. For a **boss**, combine a
steady Health, a turning Shooter, a Moving platform that starts over, and,
in its actions at death, `open_menu` to your victory menu.

On the camera, **Actions at the end of scrolling** (`on_scroll_end`) run when
the view reaches the end of the map: move to the next level (`wait` then
`goto`), bring in a boss…

The **Shoot'em up** template (module `orvyx.core.shmup_template`,
`orvyx init --template shmup`) describes the levels as text, one character
per 16 px cell: `#` rock (a wall that hurts on contact), `P` start, `d` drone
crossing the screen, `z` zigzag fighter (points "Fighter N path 1",
"… 2"… on the map), `t` aiming turret, `u` shooting power-up, `h` heart,
`B` boss. Each defeated enemy adds points to the `score` variable. The
camera zoom is chosen so that the view is about 180 pixels high. Choose the
"Pixel art" rendering when creating the project.

### The "Escadrille" demo {#la-demo-escadrille}

Orvyx comes with a shoot'em up demo, in the `orvyx/examples/shmup` folder of
the installed package: two scrolling levels, made with the Shoot'em up
template, without scripts:

- the ship: Player Controller "Stays on screen", Shooter on the attack key
  (kept from one level to the next, like health), Health;
- the **drones** cross the screen firing straight ahead, the **fighters**
  follow a zigzag on the map and aim, the **turrets** aim from the ground;
  all of them wait for the view to reach them;
- the **power-up** gives three shots in a fan (`shooter` action);
- at the end of the first level, the camera moves to the second (actions at
  the end of scrolling); at the end of the second, the **boss** goes up and
  down firing in a spiral; once defeated, it opens the victory menu (score).

The demo is written by the repository's `tools/examples/shmup.py` tool.

### Top-down racing {#course-vue-de-dessus}

On the player, the "Vehicle" **Movement** (Player Controller, `steering`)
drives it like a car: up accelerates, down brakes then reverses, left and
right turn; when stopped, the steering wheel does nothing, and in reverse it
is inverted. Its image faces right and turns with it (the Transform's
rotation is its heading). The settings:

| Field | Role |
|---|---|
| Speed | top speed on the road (pixels per second) |
| Vehicle acceleration | pixels per second²; braking is 2.5 times stronger |
| Vehicle turning | degrees per second, at full speed |
| Vehicle grip | from 0 to 1: at 1, it goes where it faces; lower, it drifts |

With a physics body (RigidBody and collider), walls stop it and take its
speed; without one, it goes through them. A round collider follows a turning
vehicle best.

The **ground** matters: tiles painted with a **surface** (see
[Surfaces](editeur.md#surfaces)) multiply its top speed (grass, mud: it slows
down gently to the new limit) and take away grip and throttle response
(ice). In a script, `engine.world.surface_at(x, y)` returns the surface at a
point. The driving itself is in `orvyx.runtime.vehicle` (`Vehicle`), without
pyglet.

### Laps {#tours-de-piste}

A race is laid out with **Race gates** (component `RaceGate`): a rectangle
(width × height) centered on the entity and turned with it. The one with
**order 0** is the start and finish line (a checkerboard in ScenEd); the
others (1, 2, 3…, numbered in ScenEd) are passed in order, gaps in the
sequence do not matter. A lap counts when the racer crosses the line again
after passing them all: cutting the track or driving it backwards does not
count. Passing means entering the rectangle: make gates wide enough to cover
the track, and place the start just before the line.

A **Race** component (`Race`, only one per scene, on the line for example)
sets the number of **laps**, the **start** (with the scene, or with the
`race` action) and actions **at each lap** and **at the finish** of the
player (open a victory menu, go to the next race…). For the HUD, the game
variables `tour`, `tours`, `chrono` (race time, `1:05.32`), `chrono_tour`
(current lap) and `meilleur_tour` (`-` before the first) follow the player.
The `race_finished` test says whether they have crossed the finish.

Before the start, a **countdown** (`countdown` of the Race, 3 seconds by
default, 0 for none) keeps the racers on the grid; the `depart` variable is
`3`, `2`, `1`, then "Partez !" ("Go!") for one second, and stays empty the
rest of the time: a HUD text showing it in large type is enough. `place` and
`coureurs` give the player's position and the number of racers.

**Opponents** are entities with a **Race driver** (`RaceDriver`): they drive
like the player (speed, acceleration, turning, grip, same surfaces) and aim
for the center of the next gate. Add gates in the bends so they follow the
track rather than cutting across the grass. **Caution in bends** (0 to 1):
how much they ease off when the bend is tight. Stuck against a wall, they
back up to get free; once finished, they coast to a stop. Give them a
physics body (RigidBody and round collider) so they bump into walls and
other racers.

In a script, `engine.race` holds the racers (`racer(entity)`: lap, lap
times, best lap), `standings()` (the ranking) and `place_of(entity)`;
`join(entity)` makes another entity race. It publishes `race.countdown`
(seconds left), `race.started`, `race.checkpoint` (entity, order),
`race.lap` (entity, lap, time) and `race.finished` (entity, time, place).

The **Racing** template (module `orvyx.core.race_template`,
`orvyx init --template racing`) describes the circuit as text, one character
per 16 px cell: `#` road, `.` grass, `:` sand, `~` mud, `i` ice (tile
surfaces), `W` tyres and `T` trees (walls), `0` the finish line, `1` to `9`
the gates, `P` the player's start, `R` an opponent's. A gate spans the road
crosswise, over its whole width. The camera follows the player's car, with a
view about 180 pixels high. Choose the "Pixel art" rendering when creating
the project. Red and white kerbs line the track ("Kerbs" layer);
`winter=True` (function `write_track`) puts snow in place of the grass and
snowy firs in place of the trees.

### The "Grand Prix" demo {#la-demo-grand-prix}

Orvyx comes with a racing demo, in the `orvyx/examples/racing` folder of the
installed package: two circuits made with the Racing template, without
scripts.

- **Le Parc** (the park): a crenellated circuit, three laps against three
  opponents, mud pits and trees; at the finish, the menu offers the next
  circuit (a button that only appears on this scene, `scene` test);
- **Le Lac gelé** (the frozen lake): two long straights on the ice, two laps
  against four faster opponents.

The layouts are drawn by the repository's `tools/examples/racing.py` tool
from each circuit's bends (a gate before and after each bend); an automatic
player finishes the race in the tests (`tests/test_demo_racing.py`).

### Real-time strategy {#strategie-en-temps-reel}

The bricks of an Age of Empires-style strategy game, without scripts:

- **camps**: a **Unit** (`Unit`) or a **Building** belongs to a camp, from 1
  to 8. Camp 1 is the player's, the others are their opponents. The **Other
  camps** target (`foes`) of an Attack, a Shooter or Contact damage hurts
  entities of a camp other than its own;
- **units**: an entity with the **Unit** component (camp, **Speed**, **Sight
  range**, **Selection size** without a collider), Health, and an Attack
  (melee) or a Shooter (ranged, **Fires**: "With the fire action", **Aims at
  its target** ticked, **Stopped by walls** unticked);
- **selection**: a left click on one of your units selects it, a rectangle
  dragged with the mouse selects all those it covers, Shift adds to the
  selection (or removes the clicked unit), a click on the ground clears the
  selection. An ellipse in the camp's color marks the selected units; a
  health bar appears above selected or wounded units. On an isometric map,
  you click on the **image** of a unit, building or resource (its visible
  part; the front one if two overlap), the ellipse is under its feet, and the
  rectangle selects the units whose body center is inside;
- **orders**: a right click on the ground sends the selected units there, in
  formation around the point, facing the march: melee units in the front
  row, then shooters, then the others (healers, workers, engines); they go
  around walls. A right click on an opponent makes them attack it. A melee
  unit goes into contact; a shooting unit stops at its **Range**. On the way,
  they do not attack; with **Ctrl + right click**, they **attack-move**,
  fighting whatever they come across (red marker);
- **retaliation**: an idle unit attacks on its own the nearest opponent that
  comes into its sight, chases it a little, then returns to its post;
- **groups**: Ctrl + a digit remembers the selection, the digit recalls it;
  twice in a row, the view jumps to it;
- **view**: a camera in **Free view** moves with the arrows, the stick, or
  the mouse at the edge of the window (see [Camera](#camera));
- **end of game**: a camp that has no living unit or building left is
  defeated (test `{"check": "camp_defeated", "camp": 2}`). When the player's
  camp is defeated, the defeat menu opens; when all their opponents are
  defeated, the project's `victory` menu, if it has one. Just before, the
  game's **summary** is put into game variables, for these menus:
  `stat_time` ("12:34"), and for the player `stat_trained` (units trained),
  `stat_lost`, `stat_killed`, `stat_built` (buildings built),
  `stat_buildings_lost`, `stat_razed` (enemy buildings destroyed),
  `stat_gathered` (resources gathered), `stat_researched`; the same as
  `stat_foe_…` for their opponents combined ("Units killed {stat_killed} —
  {stat_foe_killed}"). `self.engine.economy.stat(camp, "killed")` reads them
  in game.

The action `{"action": "send_units", "to": "Gué", "camp": 2}` sends a camp's
combat units (2 by default) to a point on the map: they attack-move toward it
(an attack planned in a graph, for example). A script goes through
`self.engine.units`: `select`, `order_move` (`attack=True`: attack-move),
`order_attack`, `stop`.

With a gamepad, the stick moves the view, but selection and orders are done
with the mouse.

#### Economy and production {#economie-et-production}

Four resources: **food**, **wood**, **gold** and **stone**.

- **camp**: an entity with the **Camp** component (any entity, invisible if
  needed) gives a camp's **starting stock** and its **Maximum population**.
  The player's stock is in the variables `nourriture`, `bois`, `or`,
  `pierre`, `population` and `population_max` (to show in the HUD:
  `{bois}`);
- **deposits**: a **Resource deposit** (`Deposit`: resource, **Amount**, 0
  for inexhaustible) is a tree, a bush, a mine. Once empty, it disappears;
- **workers**: a Unit with the **Worker** component (`Worker`: **Carries at
  most**, **Gathered per second**, **Build speed**, **Builds 1** to **12**:
  entity templates of buildings). A right click on a deposit: they gather,
  carry to the nearest drop-off that receives this resource, and go back;
  when the deposit is empty, they move to the nearest one of the same
  resource. A right click on a construction site: they build it. A worker
  does not retaliate;
- **buildings**: a **Building** (`Building`: camp, **Costs** of each
  resource, **Build time**, **Houses** population, **Receives** a given
  resource, **Trains unit 1** to **4**) blocks units' way. With a worker
  selected, the panel at the bottom of the screen shows what it builds: a
  click on a building makes it follow the mouse (red: no room or not enough
  to pay for it), a click places it and the worker goes to build; right
  click cancels. A construction site starts with 10 % of its health and
  houses, receives and trains nothing before it is finished;
- **walls**: a **Placed in a line (walls)** building is placed by dragging
  the mouse: press, drag, release places one piece per cell along the line
  (those without room or that cannot be paid for are red and are not
  placed). Workers move from a finished piece to the neighboring site. A
  **Gate (lets its camp through)** only blocks the other camps. A unit that
  no longer has a path (a closed wall) goes straight ahead and stops at the
  first building; if it belongs to an opponent and the unit is
  attack-moving (or fighting on its own), it attacks it. The Strategy
  template has a **palisade** and a **gate**;
- **ships**: a Unit with **Sails** ticked only goes on water tiles (`eau`
  property): it has its own path grid and stops at the shore. A building
  with **Built on the shore** ticked (a harbor) is placed straddling the
  shore, back on land, front in the water; the ships it trains come out on
  the water. A deposit with **In the water** ticked (fish) is only gathered
  by sailing workers, and they deliver to a building on the shore; workers
  on foot do not gather it. The AI does not build harbors. The Strategy
  template has a harbor, the fishing boat, the galley (archers) and shoals of
  fish ("F" on its map);
- **technologies**: an entity template with the **Technology** component
  (`Technology`: **Research time**, costs, **Only entities with** a given
  component, **Effect 1** to **3**) goes into a building's **Trains** slot,
  like a unit: it appears in its panel, is paid for, takes its place in the
  queue. Once the research is finished, each effect
  "`Component.setting+value`" (`Attack.amount+2`, `Unit.speed+6`,
  `Health.maximum+10`: health follows) is added to the camp's entities,
  present and trained later. A technology is researched only once per camp
  (`economy.has_researched`, event `economy.researched`); the AI does not
  research them. The Strategy template has a forge (forging, fletching,
  chain mail), herbalism at the church and the wheelbarrow at the town
  center;
- **healers**: a Unit with the **Healer** component (`Healer`: **Heals** so
  much health each time, **Time between two heals**, **Healing range**,
  **Also repairs buildings**) gives health back to its camp's wounded units:
  when idle, it goes by itself to heal the nearest one it sees; a right click
  on a wounded ally sends it there. It does not fight. The Strategy
  template's monk (trained at the church) is one;
- **training**: with a building selected, the panel shows the units it
  trains (a **Unit** also has a price, a **Training time** and a
  **Population**). A click queues them (5 at most), a click on the queue
  cancels the last one and refunds; a right click on the ground sets the
  rally point. Training waits while the population is at its maximum (build
  houses). A blue bar above the building shows how far the training (or
  research) has got, and how many are waiting in the queue;
- **keys**: the panel's buttons (build, train, research) each have a key,
  written in their corner: E, R, T, Y, U, F, G, B, N, M, K, O, in order (the
  letters the view movements leave free, in AZERTY as in QWERTY).

A script goes through `self.engine.economy`: `stock`, `add`, `pay`, `gather`,
`build`, `place`, `train`, `cancel`, `set_rally`. Events:
`economy.changed`, `economy.delivered`, `building.placed`,
`building.completed`, `unit.trained`, `economy.refused`.

#### Computer-controlled opponents {#adversaires-menes-par-lordinateur}

On an opponent's **Camp** component, **Controlled by the computer**:
**Easy**, **Normal** or **Hard** (**No**: nobody controls it; camp 1, the
player's, never is). The AI plays by the same rules as the player, with its
camp's workers, buildings and entity templates. At regular intervals (more
often on hard), it:

- sends its idle workers to gather the resource it lacks most: a fixed
  share of each resource (mostly food and wood), plus what it lacks for its
  next technology (the gold for a research, for example); every 10 s at
  most, it moves a gatherer from the best-supplied resource to the one that
  is lacking;
- trains workers until it has **Computer: wanted workers**;
- builds a house when the population approaches the maximum, buildings that
  train fighters (of different kinds: one on easy, two on normal, three on
  hard), a drop-off near deposits too far from its own; it leaves a passage
  around them; a **harbor** on its side of the water (the straight path from
  its base to the harbor does not cross water; with no room, it tries the
  next shoals, then tries again 20 s later), facing fish close to its base,
  once 8 workers are trained (then two fishing boats); never warships;
- trains fighters up to the size of its next attack (plus two); past half
  of that, it no longer touches what it is saving for its next technology;
- **researches** (normal and hard) the technologies it can pay for twice
  over;
- **defends**: when one of its buildings or units is hit, or an opponent
  approaches its buildings, its idle fighters go and attack; with three or
  more opponents near its base, it also recalls its army that went off to
  attack;
- **attacks**: after **Computer: first attack after**, as soon as it has
  **Computer: attacks with** idle fighters, they attack-move toward the
  nearest enemy building. Each attack makes the next one bigger. **Waves**
  also leave at regular intervals (5 min on easy, 3 on normal, 2 on hard
  after the last attack) with what it has, at least half; one attack out of
  two is a **raid** on the enemy workers.

The difficulty also changes its workers' gathering speed (× 0.7 on easy,
× 1.3 on hard), and the size and timing of its attacks. Events:
`strategy.attack` (camp, units, target), `strategy.defend` (camp,
opponent).

#### Map and fog {#carte-et-brouillard}

Two checkboxes on the main camera:

- **Minimap**: at the top right of the screen, the world in miniature: the
  ground, the walls, the deposits (color of their resource), the units and
  buildings (color of their camp), the fog and the view frame. A click (or a
  drag) on it brings the view there, a right click sends the selected units
  there. On an isometric map, it shows the map as you see it, as a diamond.
  It is 170 px wide, less in a small window (at most a quarter of its width
  and 30 % of its height);
- **Fog of war**: the map is covered with 32 px cells, **black** as long as
  they have never been seen, **darkened** once seen, **clear** within sight
  range of one of the player's units (the Unit's **Sight range**) or
  buildings (the Building's **Sight range**). In a darkened cell, you see
  the terrain, deposits and enemy buildings, not enemy units (nor their
  health bar). On an isometric map, the cells stay square in map space: they
  are drawn as diamonds. The edges are softened: each cell blends into its
  neighbors.

When one of the player's units or buildings is hit by an opponent, the game
raises the alarm: the **Alert** sound of the player's Camp, the message "Vous
êtes attaqué !" ("You are under attack!") under the resource bar, a red
square blinking on the minimap (`minimap.ping(x, y)`) and the event
`camp.attacked`. No more than one alert every 12 s, except elsewhere on the
map.

A script goes through `self.engine.fog`: `visible_at(x, y)`,
`shown(entity)`, `reveal_all()` (reveal everything, at the end of the game
for example).

#### The Strategy template {#le-modele-strategie}

The **Strategy** template (module `orvyx.core.rts_template`,
`orvyx init --template strategy`) creates a two-camp game: each has a town
center (it receives all resources and trains villagers), three villagers and
a militiaman; the opponent is controlled by the computer (Normal). Villagers
build houses, farms (a building that is also a food deposit), storehouse,
barracks (militiamen), archery range (archers), watchtower (it shoots, like
the town center), forge (technologies), church (monks), siege workshop
(catapults), harbor (fishing boats, galleys), palisades and gates. Each camp
has its own entity templates (`prefabs/1/`, `prefabs/2/`) and images, in its
color. The map is described as text, one character per 16 px cell: `.`
grass, `~` water, `F` fish in the water, `T` tree, `B` berry bush, `G` gold,
`P` stone, `1` to `4` a camp's town center. The camera is in free view, with
minimap and fog; the HUD shows the stock; the `victory` and `defeat` menus
show the game's summary, the player against their opponents.

### The "Deux Rives" demo {#la-demo-deux-rives}

Orvyx comes with a strategy demo, in the `orvyx/examples/strategy` folder of
the installed package: two maps made with the Strategy template, without
scripts.

- **La Plaine** (the plain): an easy opponent, on the other side of a large
  plain dotted with groves and mines; on victory, the menu offers the next
  map;
- **Les Deux Rives** (the two banks): a river crossed at three fords, two
  opponents (normal and hard), who also fight each other.

### Traps and checkpoints {#pieges-et-points-de-reprise}

In TileMapEd, areas (an object layer that is not "Collisions") make traps and
checkpoints, without scripts:

- an area with the `degats` property (a number) hurts the player standing in
  it, once per invulnerability period: **spikes**, **lava**. They are pushed
  back, upward in a platformer, backward otherwise;
- with the `reprise` property (boolean true) as well, they are brought back
  to their last checkpoint instead of being pushed back: a **pit**;
- an area with the `checkpoint` property (boolean true) is a
  **checkpoint**: entering it remembers where the player stands.

The player returns to the scene's last checkpoint when they fall into a pit,
when they choose "Recommencer" (Restart) after a defeat, and with the
`respawn` action. Without a checkpoint reached, they return to where they
entered the scene. The checkpoints reached are kept with the game (saves
included). The engine publishes `checkpoint.reached` (area name) and
`player.respawned` (player).

## Pickups {#objets-a-ramasser}

The **Pickup** component makes a coin, a key or a heart: the player picks it
up by touching it (within **Range** pixels), and it disappears for good (it
does not come back with the scene, nor when a save is loaded). What it does,
in order:

- **Item** and **Count**: gives an item of the [inventory](#inventaire);
- **Adds to variable** and **Amount**: counts coins (`pieces`), or adds
  money (`argent`);
- **Heals**: gives health points back to the player;
- **Actions on pickup**: [actions](#actions-sans-script) (`"self"`: the
  pickup), for example opening a door when the key is taken;
- **Sound** and **Effect**: a sound effect and a burst of particles.

The engine publishes `pickup.collected` (pickup, player). [Checking the
project](editeur.md#verifier-le-projet) reports an unknown item or action.

## Inventory {#inventaire}

The game's items are described in `items/*.json` (see [the project
format](format-projet.md#les-objets-itemsjson)): name and description
(translated), icon, stacks or not, price, actions when used, consumed or
not. **Game → Game Items…** edits them in the editor.

The player receives them without scripts:

| Action or test | Effect |
|---|---|
| `{"action": "give", "item": "potion", "count": 2}` | gives items (only one if it does not stack) |
| `{"action": "take", "item": "cle"}` | removes some; fails if there are not enough |
| `{"action": "use_item", "item": "potion"}` | the player uses it (its actions, then it disappears if consumed) |
| `{"check": "has_item", "item": "cle", "count": 1}` | the player has at least that many |

The inventory is kept in the game's memory (`self.game["inventaire"]`): it is
saved with it. A script uses it too: `self.engine.inventory.give("potion")`,
`.take(…)`, `.has(…)`, `.use(…)`, `.contents`.

**Inventory menu**: **I** or **Tab** key (the gamepad's **Y** button), or
"Inventory" in the pause menu. It shows each item (icon, name, count) and the
description of the selected one; Enter uses it (a potion heals). The same key
closes it. A project's `menus/inventory.json` replaces it: the element with
`id` `items` becomes the list of items, the `description` element the
description.

### Chests, doors, switches, blocks {#coffres-portes-interrupteurs-blocs}

The bricks of a dungeon, without scripts, each a component to add to an
entity that has an image:

- **Chest** (`Chest`): the player opens it with **Enter**, **Space** or the
  **A** button when right next to it. They receive the **Item inside**
  (**Count** times), the image becomes the **Open image**, the **Actions on
  opening** run. An open chest stays open (even after a save).
- **Locked door** (`Lock`): give it a collision box, and it is an obstacle.
  With a **Key item**, the player who touches it while holding the key opens
  it (the key is used up if **Uses the key** is ticked); without the key,
  Enter in front of it shows the **Message without the key** ("C'est fermé à
  clé.", "It's locked."). With **Opens when the variable is true**, it opens
  by itself when that game variable becomes true (a switch, a quest). An
  opened door disappears for good.
- **Switch** (`Switch`): it holds a game **Variable** (true: on). A
  **lever** toggles with Enter; a **pressure plate** is on as long as someone
  (the player, a block, an enemy) stands on it (tick **On the ground** in its
  Sprite: it is drawn beneath the characters). When on, it shows the **On
  image**; its **Actions when switched on** and **off** run at each change.
- **Pushable block** (`Pushable`): an obstacle (collision box, no rigid body)
  that the player pushes by walking against it for **Push for** seconds: it
  slides one **Step** (16 px), if the space is free. Its position is
  remembered.

A classic puzzle: a pushable block onto a pressure plate whose variable opens
a door (the door's `variable` = the plate's). Events: `chest.opened` (chest,
item), `lock.opened`, `switch.changed` (switch, on), `block.pushed`.
[Checking the project](editeur.md#verifier-le-projet) reports an unknown item
or key.

### The "Le Donjon" demo {#la-demo-le-donjon}

Orvyx comes with a top-down action-adventure, in the `orvyx/examples/dungeon`
folder of the installed package, made with the **Top-down** template: five
rooms, without scripts.

1. **The entrance**: a chest gives a small key, which opens the pool's door.
2. **The pool**: water (automatic tiles), jellies; a lever opens the east
   gate; to the north, the guardian's door wants the big key.
3. **The puzzle**: a pushable block at the end of a corridor, onto a pressure
   plate that opens the gate of a chest (a small key).
4. **The crypt**, behind a locked door: skeletons (Attack with wind-up, Brain
   that chases) and the chest with the big key.
5. **The guardian**: a giant jelly whose Brain backs off after each hit
   taken and goes into "Furie" (fury) below half its health; once defeated
   (actions at death), it opens the stairway gate, which ends the game.

The HUD counts the small keys (`{items[cle]}`), shows the big key when you
have it (`has_item` condition) and the guardian's health during the fight.

The **Top-down** template (module `orvyx.core.topdown_template`) describes
the maps as text, one character per cell: `#` wall, `~` water, `S` exit
stairway, `P` start, `e` jelly, `h` heart, `k` key chest, `L` locked door,
`l` lever and `g` its gate, `_` pressure plate and `G` its gate, `O` block. A
new Top-down project gets a first room. The demo is written by the
repository's `tools/examples/dungeon.py` tool.

### Money and shop {#monnaie-et-boutique}

The player's money is the game variable `argent`: you give it with
`{"action": "add", "var": "argent", "value": 3}`, you test it with
`{"if": "argent", "ge": 10}`. It is shown in the inventory.

| Action | Effect |
|---|---|
| `{"action": "buy", "item": "potion"}` | buys an item at its price (`price`: another price, `count`: several); fails without enough money |
| `{"action": "sell", "item": "epee"}` | sells an item (half its price, or `price`) |
| `{"action": "shop", "items": ["potion", {"item": "epee", "price": 8}], "sell": true, "title": "Chez Lise"}` | opens the shop |

The shop (`shop` menu) shows the player's money, one line per item (icon,
name, price) and the description of the selected one; Enter buys it. Without
enough money, the purchase is refused: "Not enough money." (likewise for an
item that does not stack and that you already have). With `"sell": true`,
"Sell" switches to the list of the player's items that have a price. From a
dialogue with choices, the `shop` action in a choice's actions opens the shop
(`"end": true` ends the dialogue at the same time). A project's
`menus/shop.json` replaces the layout (elements `title`, `money`, `items`,
`description`, `message` and `mode`).

## Quest log {#journal-de-quetes}

Quests are described in `quests/*.json` (see [the project
format](format-projet.md#les-quetes-questsjson)): a title, a description and
steps, texts or keys from the language files (translated). **Game → Game
Quests…** edits them in the editor.

They are advanced without scripts, from a dialogue, an area, a menu or an AI
state:

| Action or test | Effect |
|---|---|
| `{"action": "quest_start", "quest": "pont"}` | starts the quest (nothing if it is already started or finished) |
| `{"action": "quest_step", "quest": "pont"}` | moves to the next step (`step`: to this step, counting from 0); starts the quest if needed |
| `{"action": "quest_done", "quest": "pont"}` | finishes the quest, even if it had not started |
| `{"check": "quest_active", "quest": "pont"}` | the quest is in progress |
| `{"check": "quest_done", "quest": "pont"}` | the quest is finished |

A finished quest stays finished: it does not start again. A quest that starts
or finishes is announced at the top of the screen ("New quest: …", "Quest
completed: …") for three seconds of play; a script shows others with
`self.engine.ui.notify("…")`.

The log is kept in the game's memory (`self.game["quetes"]`): it is saved
with it and cleared by a new game. A script uses it too:
`self.engine.quests.start("pont")`, `.step(…)`, `.done(…)`, `.is_active(…)`,
`.is_done(…)`, `.active()`, `.finished()`; the events `quest.started`,
`quest.step` and `quest.done` are published on the bus.

**Quests page**: **L** key (the gamepad's **Back** button), or "Quests" in the
pause menu. It shows the quests in progress (title and current step), then
the finished quests. The same key closes it. A project's `menus/quests.json`
replaces it: the element with `id` `active` becomes the quests in progress,
`finished` the finished quests (under `finished_title`).

## Walls, areas and doors (TileMapEd) {#murs-zones-et-portes-tilemaped}

They are drawn with TileMapEd's object tools (see the
[tutorial](../tutoriels/carte-de-tuiles.md)).

- An object layer named "Collisions" (or with the `collision` property)
  gives the walls. The edge of the map is a wall.
- A wall with the `traversable` property (boolean true) is a **one-way
  platform**: it only blocks what comes from above. In a
  [platformer](#jeu-de-plateforme), you jump through it from below and land
  on it when falling; down + jump drops through it.
- The other object layers give **areas**: you enter them without being
  stopped.
- An area with the `cible` property (a scene file) is a **door**; `arrivee`
  names the object of the arrival map where the player appears; `transition`
  and `couleur_transition` replace the project's fade for that door (see
  [Scene transitions](#transitions-de-scene)).
- An area with the `dialogue` property is read with the Action key (a sign).
- An object with the `particules` property emits an effect (a chimney:
  `fumée`).
- An area with the `meteo` property changes the weather (see
  [Weather](#meteo)).
- An area with the `action` property runs actions when the player enters it,
  `action_sortie` when they leave (see [Actions without
  scripts](#actions-sans-script)).
- An area with the `graphe` property (a `logic/*.graph` file) runs the
  `enter` and `exit` events of that [node graph](#graphes-de-nuds), instead
  of or in addition to `action` and `action_sortie`.

A map rotated in ScenEd (rotation of the Transform) is also rotated in the
game, with its walls and areas: it turns around its top-left corner. Tiles
flipped or rotated in Tiled, and rotated objects, are read as in Tiled.

### Isometric maps {#cartes-isometriques}

A Tiled map with **isometric** orientation (diamond-shaped cells) plays like
any other: just place it in the scene (Tilemap Renderer component). The game
stays **in map space**, the space of Tiled's objects: a cell there is a
square with a side of "tile height" (32 × 32 for 64 × 32 tiles). Entity
positions, walls, areas and doors, physics, AI and pathfinding are counted
there, as on an ordinary map; only the display is projected as diamonds.

- **Ground and scenery**: the first tile layer is the ground, drawn beneath
  everything else. The following layers (trees, walls, rocks: tiles taller
  than a cell, aligned on the bottom of their diamond as in Tiled) are
  **sorted with the entities**: whatever is lower on screen goes in front. So
  the hero goes behind a tree when walking up, in front when walking down.
  The layer property `trier` (boolean) changes this choice.
- **Entities**: an entity has its **feet** on its position (the bottom of
  its image), and their depth is what counts for sorting. Its collider is a
  map-space box around the feet. The Sprite's **Feet above the bottom of the
  image** setting (`foot`, in image pixels) raises that point within the
  image: for a building drawn on its footprint, it is the distance from the
  bottom corner of the diamond to its center (half the diamond's height), and
  the entity's position is then the center of the footprint. ScenEd shows the
  image in the same place.
- **Player**: they move in eight directions on screen: the right arrow takes
  them to the right of the screen (diagonally in the map), at their speed.
  With **Follow isometric axes** (Player Controller component), right and
  left follow one axis of the map, up and down the other (screen diagonals),
  as in games played "on the diamond".
- **Animations**: with four or eight directions, chosen from the on-screen
  movement (see [Animations](#animations)).
- **Camera**: it follows the player and stays within the rectangle that
  contains the map's diamond; the dead zone is in screen pixels.
- **Faded scenery**: a sorted tile (a tree, a wall) that passes in front of
  the player and hides them becomes transparent, then comes back when they
  leave it. Only its opaque pixels count: the transparent corner of a house's
  image does not make it fade. The layer property `estomper` (boolean) set to
  false prevents it.
- **Shadow**: each animated character has a small shadow on the ground, under
  their feet, which helps to see where they stand. Its width follows the
  visible part of the image (the first frame of a sheet), not the whole cell:
  a cell widened for an axe swing does not give too big a shadow. A unit
  hidden by the fog also hides its shadow.
- **Tile objects** (a house, a rock placed in an object layer, see [the
  editor](editeur.md#objets-tuiles)): sorted with the entities by their
  **footprint**. A character behind the house goes behind it, beside or in
  front of it they go in front, even when the footprint is long and narrow.
  They fade like the scenery.

**Platforms and stairs** (height): a tile layer that has the `niveau`
property (integer, 1 and up) is a **level**: each of its painted cells is
ground at that height (a platform, a roof). A tile that has the `escalier`
property links its layer's level (0 without the property) to the one above.
In the game:

- you only go up and down by the stairs: the edge of a platform is a wall,
  from below as from above;
- a character on a platform is drawn higher (their shadow too), and higher
  and higher while climbing the stairs; they go in front of the block that
  carries them, and that block does not fade under their feet;
- pathfinding (AI, mouse movement) goes through the stairs, and a click on
  the top of a platform aims at the platform;
- a level's height on screen is the map property `hauteur_niveau` (pixels),
  by default the height of a cell: a 64 × 64 block on 64 × 32 cells has its
  top right there.

The level layer is not offset: its tiles are drawn like the others (the
platform block carries its own sides). What is placed *on* the platform (a
tree) goes in a layer of the same level, offset upward by the level's height
(vertical offset of the layer, as in Tiled). The isometric template has a
small platform and its stairs.

**Screen effects** (Ambience component, see `orvyx.runtime.post`): a last pass
over the whole image of the world (the interface stays sharp) adds **bloom**
(whatever exceeds the brightness **threshold** glows), **chromatic
aberration** (red and blue shifted toward the edges), **big pixels** (in game
pixels), the **CRT screen** (curved edges, scanlines), film **grain** and
**heat haze**. A script varies them like the rest of the ambience:
`self.ambience({"heat": 0.6}, fade=3)`.

**Project shaders** (see `orvyx.core.shaders`): a `.glsl` file of the project
(in `assets/shaders`) describes an effect with a function
`vec4 effect(vec4 color, vec2 uv, vec2 pixel)`; Orvyx provides `time`,
`resolution` and `pick(uv)` (the image's color at `uv`). The **Shader**
component plugs it into the entity's sprite (flash, outline and dissolve are
added to it), the **Screen shader** component into the whole screen, after
lighting and screen effects. Each `uniform` of the file becomes a setting of
the component in the inspector; the comment following its declaration
describes it (`uniform float force; // Force : 0 .. 2 = 1`, a color:
`uniform vec3 lueur; // Lueur = #ffd080`). In game, a modified file is
reloaded at once; a compilation error is written to the log with the file's
line, and the image is drawn without the effect. In ScenEd, the component's
**Preview…** button shows the effect without running the game: the entity's
sprite (or the scene's image, for a screen shader) passed through the shader,
animated, with the inspector's settings; the file is reread as soon as it
changes and an error is shown under the image. Building the game takes the
shaders along with the project's other files.

**Transition styles** (see `orvyx.core.transitions`): the veil of a scene
change becomes opaque (`fade`), or falls in squares (`dissolve`), sweeps the
screen (`wipe`), closes as an iris (`circle`) or a diamond (`diamond`), comes
down as blinds (`blinds`). The default style is set in the `transition`
section of the manifest (`"style": "circle"`), a door's by its
`style_transition` property, a `goto` action's by `fade_style`.

**Visual effects** (see `orvyx.runtime.visual_fx`): all the world's images are
drawn by the same shader, which adds effects at no extra cost. An entity that
takes a hit **flashes** for an instant (white flash; the Health's `flash`
turns it off); the **body** of a dead unit crumbles into grains edged with
embers. The **Visual effects** component (`VisualFx`) adds to the sprite an
**outline** (thickness in image pixels, color), a **wind sway** (the top of
the image moves, the foot stays: trees, grass, banners) and a **camp color**
(the pixels of one hue, blue by default, take the chosen color while keeping
their shading: a single sheet for all players). A script can play with them:
`engine.render.drawable_of(entity).set_effects(outline=1, outline_color="#ffd040")`.
The outline is drawn within the image's transparent edges. On a graphics card
too old for the shader, images are drawn without effects.

**Relief** (gently sloping hills, see `orvyx.core.relief`): an isometric map
can have a height per **cell corner**, a level from 0 (the plain) to 35. Each
level raises the ground by `relief_step` pixels on screen (by default a
quarter of a cell). It is shaped in TileMapEd with the
[Relief](editeur.md#relief) tool; it is stored in the map properties `relief`
(one line of digits per row of corners) and `relief_step`. Two neighboring
corners never differ by more than one level: hills rise gently. In the game:

- a cell whose corners do not have the same level is a **slope**: its diamond
  is distorted and takes the slope's light (it comes from the top left of the
  screen: the side facing it is lighter, the other darker); that is what
  makes the relief visible;
- tiles of sorted layers (trees, walls) rise by the height of their cell's
  center; characters, their shadows, the fog and the lights rise with the
  ground under them; a click aims at the ground point seen under the mouse;
- the game itself stays flat: physics, paths and areas do not change;
- **combat**: a blow struck from at least one level higher than the target
  does 1.25 times its damage, from at least one level lower 0.75 times;
- **building**: you cannot build on a slope of more than half a level under
  the building (neither the player nor the computer); a flat plateau, even a
  high one, is fine.

Relief and platforms go together on the same map, but a platform placed on a
slope does not follow the slope: keep the ground flat under them. The "Les
Marches" demo has hills on both sides of the river.

**Mouse movement** (on any map): with **Mouse movement** (Player Controller
component, ticked in the isometric template), a click on the map sends the
player there, going around walls (the AI's pathfinding); a mark on the ground
shows where they are going. A movement key takes back control; blocked on the
way (a character, a closed door), they stop.

**Solid tiles** (on any map, isometric or not): a tile that has the `solide`
property (`true`, or a number between 0 and 1: the side of a square centered
in the cell) is a wall wherever it is painted; neighboring full cells in a
row make a single wall. See [the editor](editeur.md#tuiles-solides).

**Water tiles**: a tile that has the `eau` property (`true`) is water, where
**ships** sail (see the strategy game's ships). The Strategy templates put it
on their full water tiles (which are also solid: other units do not go
there). In TileMapEd, the **Water** checkbox under the tileset sets it on the
selected tile (a blue corner marks it in the tileset). A harbor must have its
front on a water tile and its back on dry land: on a gently sloping shore,
also mark as water the shore tiles that are half in the water.

A project created with the **Isometric** view (launcher) starts from such a
map, its tiles and a player ready to play; TileMapEd and ScenEd edit
isometric maps as diamonds (see [the editor](editeur.md#cartes-isometriques)).

**Staggered maps** (*staggered* in Tiled): diamonds arranged in a staggered
pattern, every other row (or column) offset by half a cell; the map is a
rectangle on screen. The game plays it like the equivalent isometric map:
everything above also applies to it (sorting, solid tiles, platforms,
pathfinding), you do not leave its rectangle and the camera stays within it.
The scene's entities are in the space of this isometric map, as ScenEd shows
them; the map's objects (doors, areas) stay in screen pixels, as in Tiled.

Tiled's hexagonal maps are not supported yet: checking the project reports
it.

### The "Le Village" demo {#la-demo-le-village}

Orvyx comes with a small isometric game, in the `orvyx/examples/village`
folder of the installed package, made with the "Isometric" template, without
scripts. The Elder (Dialogue) has lost her medallion: the key to her house is
in a chest on the hill (a platform and its stairs), where a wolf prowls and
chases the hero; the locked door opens with the key; the inside of the house
is a **staggered** map, with its furniture as tile objects and the
medallion's chest; bringing it back finishes the quest. The houses and the
well are tile objects sorted by their footprint, the trees are sorted and
faded scenery. The hero moves with the keyboard or the mouse (click to go).
The demo is written by the repository's `tools/examples/village.py` tool.

### Scene transitions {#transitions-de-scene}

Each scene change goes through black: the screen covers over in 0.3 s, the
new scene is loaded and the camera joins the player, then the screen
uncovers in 0.3 s. The same goes for a door, the `goto` action, "New game"
(after a first game), "Continue", "Load the save", "Restart" and opening the
defeat menu. During the fade, keys and the gamepad are ignored: the player
does not move, a menu does not receive the same key twice. Once the screen is
uncovered, areas stay ignored for a short moment: arriving on a door does not
immediately send you back.

The fade is set in three places, from the most general to the most precise:

| Where | Settings |
|---|---|
| Project manifest | `"transition": {"duration": 0.3, "color": "#000000"}` in `engine`; `"transition": false`: never a fade |
| Door (TileMapEd) | properties `transition` (seconds, 0: no fade) and `couleur_transition` (`#rrggbb`) |
| `goto` action | settings `fade` (seconds) and `fade_color` |

The duration is that of each half: 0.3 s to cover, as much to uncover.
**Game → Check the project** reports a badly written duration or color. A
script can make its own fade:
`self.engine.transition.fade(lambda: …, duration=0.5, color="#ffffff")` does
the action in the black; the events `transition.covered` and
`transition.done` are published on the bus.

## Controls {#commandes}

The game does not read keys but **actions**. By default:

| Action | Keyboard | Gamepad |
|---|---|---|
| `move_up`, `move_down`, `move_left`, `move_right` | arrows, ZQSD and WASD | left stick, D-pad |
| `confirm` | Enter, Space | A |
| `cancel` | Backspace, X | B |
| `attack` | J, C | X |
| `jump` | Space | A |
| `inventory` | I, Tab | Y |
| `quests` | L | Back |
| `pause` | P, Esc | Start |

The `input` section of the manifest (or **Game → Game Settings**, see [the
editor](editeur.md#parametres-du-jeu)) changes these keys or adds actions to
the game:

```json
"input": {
  "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"}
}
```

- `keys`: pyglet key names (`A`…`Z`, `_0`…`_9`, `F1`…`F12`, `UP`, `SPACE`,
  `ENTER`, `LSHIFT`, `LCTRL`, `NUM_0`…);
- `buttons`: `a`, `b`, `x`, `y`, `start`, `back`, `guide`, `leftshoulder`,
  `rightshoulder`, `leftthumb`, `rightthumb`;
- `axes`: `leftstick_up` (and `_down`, `_left`, `_right`), likewise for
  `rightstick` and `dpad`, as well as `lefttrigger` and `righttrigger`;
- `label`: name shown to the player. Without `label`, it is the text
  `input.<action>` of the language files, otherwise the action's name.

A list given replaces the default one; the others stay. A script reads an
action with `self.pressed("dash")` (just pressed) or `self.held("dash")`
(held); a [node graph](#graphes-de-nuds), without a script, with the events
`pressed:dash`, `held:dash` and `released:dash`.

**The player changes their keys** in **Options → Controls**: confirm a line,
then press the new key (Esc cancels). A key already taken by another action
is refused, with a message. Only `confirm` and `jump` can share a key: Space
talks to whoever is in reach, otherwise jumps. A press that closes a menu or
opens a dialogue is not also used by the game. **Default controls** gives
back the game's own. Their choices are kept in their settings (see below),
along with the language and the volumes.

When a gamepad is plugged in, each line also shows its buttons ("Attack: J,
C · X"); confirm the line with the gamepad, then press the new button (Start
cancels). Choosing a button for a direction (`move_up`…) keeps the stick and
the D-pad.

### Gamepad {#manette}

- A gamepad **plugged in during the game** is recognized at once; a gamepad
  **unplugged** during play opens the pause menu (events
  `input.pad_connected` and `input.pad_disconnected`).
- **Driving**: the triggers are analog, the right one accelerates and the left
  one brakes, in addition to the stick and the keys.
- **Rumble**: the gamepad rumbles a little when the player is hit; the
  `rumble` action (`strength` from 0 to 1, `duration` in seconds) makes it
  rumble whenever you want (a chest opening, an explosion). The player turns
  it off in **Options → Rumble**, a checkbox that only appears with a gamepad
  plugged in (`controller` test); their choice is kept in their settings.
- **Clickable entities**: when the scene has no player to steer (a tower
  defense), the directions move from one clickable entity to the nearest in
  that direction, framed in yellow, and `confirm` clicks it. Moving the mouse
  removes the frame. The keyboard arrows do the same.

[Checking the project](editeur.md#verifier-le-projet) reports an unknown key,
button or axis (error), a key bound to several of the game's actions, and a
script that reads an action the game does not define (warnings).

## Menus {#menus}

Esc or P opens the pause menu (Resume, Save, Options, Main menu, Quit game).
`"title_screen": true` in the manifest's `engine` section opens the game on a
title menu. Options sets fullscreen, language, volumes and
[controls](#commandes). In fullscreen, the screen keeps its resolution and the
game's image is enlarged by the largest whole number that makes it fit (×2 for
a 960×540 game on a 1920×1080 or a 3440×1440 screen): the game shows a little
more around, without the pixels shrinking.

**Defeat**: when the player drops to 0, the "You have fallen" menu opens a
second later (time to see them fall; they no longer move), and the game
freezes underneath. It offers:

- **Load the save** (if there is one; `load_game` action);
- **Restart**: the scene starts again as it is saved, the player at their
  starting place with full health; the game's memory (variables) is kept
  (`restart` action);
- **Main menu** (if the game has a title menu) and **Quit game**.

If the game has a [score](#score-et-meilleurs-scores), it shows it, and "New
record!" if it beats the table.

Backspace and Esc do not close it. A project's `menus/defeat.json` menu
replaces it (see [Your own menus](#menus-a-soi)): in ScreenEd, opening
"defeat" starts from the engine's.

The game remembers these settings from one launch to the next. They are saved
in the player's folder, not in the project, so each player has their own:

| System | File |
|---|---|
| Linux | `~/.local/share/<game name>/settings.json` |
| macOS | `~/Library/Application Support/<game name>/settings.json` |
| Windows | `%LOCALAPPDATA%\<game name>\settings.json` |

Only the settings the player has changed are written there. The others
follow the manifest: the default language and fullscreen. If the file is
damaged, the game still starts with the manifest's values.

The game run with F5 from the editor also uses this file. To get back the
manifest's values, delete it.

### Saving {#sauvegarde}

"Save", in the pause menu, saves the game. "Continue" then appears at the top
of the title menu and resumes it. A save contains:

- the scene where the player is;
- their position and health;
- in this scene, the NPCs and enemies: their position, their health, the
  state of their Brain and the time spent in it (a guard in "Halte" resumes
  in "Halte", without redoing its entry actions);
- the inventory, the money and the quest log;
- entities removed for good: a defeated enemy, a picked-up item come back
  neither when you return to the scene nor when you load (only with a "New
  game");
- the scripts' memory (`self.state` and `self.game`) of all the scenes
  visited: an opened chest stays empty, a guard moved aside stays aside;
- in a strategy game: the units trained and buildings placed during the
  game, each camp's stock, construction sites and their progress, training
  queues and rally points, what is left in each deposit, the workers' tasks
  and the units' orders, where each camp's AI stands, what the fog has
  already revealed and the position of the free view.

The save is `saves/partie.json`, in the same player folder as the settings.
"New game" starts from scratch but does not erase it: you can always go back
to "Continue". If the file is damaged, or if its scene has disappeared from
the project, "Continue" does nothing, reports it in the console, and the line
disappears from the menu.

To pick up an item, the action `{"action": "remove"}` (or `"entity":
"Gemme"`) removes it for good. A script can call
`self.engine.remove_entity(entity)`; with `forever=False`, the entity comes
back when you return to the scene.

What the save does not keep: the position of entities in other scenes (they
go back to their starting place, except those moved by the `move` action with
`"keep": true`, like the demo's guard), dialogues in progress, projectiles and
particles; in a strategy game, the selection, groups and the units' already
computed path (they compute it again). A save from a previous version of
Orvyx can be read: what it does not contain goes back to its starting state.

A manager (or a script that adds one) keeps its own state by defining
`export_state()`, which returns a JSON dictionary (or `None`: nothing to
keep), and `import_state(state)`, called on loading once the scene and its
entities are in place.

### Your own menus {#menus-a-soi}

The title, pause and options menus are described in JSON, like the ones you
add. A project file `menus/<name>.json` adds a menu, or replaces the engine's
menu with the same name (`title`, `pause`, `options`, `defeat`). The demo's
title menu (`menus/title.json`):

```json
{
  "opaque": true,
  "back": false,
  "background": {"color": "#10142e", "image": "assets/ui/fond_titre.png"},
  "size": 26,
  "flow": {"anchor": "top", "y": "52%", "spacing": 54},
  "elements": [
    {"type": "image", "image": "assets/ui/logo.png", "anchor": "top", "y": "8%", "width": 600},
    {"type": "button", "text": "menu.continue", "action": {"action": "continue"},
     "if": {"check": "saved"}, "hide_if_failed": true},
    {"type": "button", "text": "menu.new_game", "action": {"action": "new_game"}},
    {"type": "button", "text": "menu.options", "action": {"action": "open_menu", "menu": "options"}},
    {"type": "button", "text": "menu.quit", "action": {"action": "quit"}}
  ]
}
```

| Element (`type`) | Effect |
|---|---|
| `text` | a text |
| `image` | an image of the project (`width`, `height`: its size; only one keeps its proportions) |
| `button` | a button: its `action` are [actions without scripts](#actions-sans-script) |
| `slider` | a slider: `value` is `music_volume` or `sound_volume` |
| `checkbox` | a checkbox: `value` is `fullscreen` |
| `choice` | a value you scroll through: `value` is `language` |
| `bar` | the health bar of the entity named `entity` (`player`: the player), `width` × `height` pixels (160 × 10), `color` and `back`; hidden when the entity is not there or is dead (a boss's health, on the HUD) |

**Placement**: `anchor` attaches the element to an edge or corner of the
window (`top_left`, `top`, `top_right`, `left`, `center`, `right`,
`bottom_left`, `bottom`, `bottom_right`); `x` and `y` offset it, in pixels or
as a percentage of the window (`"8%"`), y downward. Elements without `anchor`
follow one another in the menu's **column** (`flow`: anchor, position,
`spacing`); `margin` adds space after an element.

**Style**: `size` (text size), `color`, `selected_color` (selected element),
`font` (font name or `.ttf` file of the project), on an element or for the
whole menu. The menu has a background (`background`: color, image stretched
over the window); `opaque` hides the game, otherwise it stays visible,
darkened. `back: false` prevents Backspace from closing the menu (title
menu).

**Texts**: a text is a key of the language file's `texts` (or the text
itself), translated into the game's language; `{title}` is the game's title,
`{value}` the value of a slider, checkbox or choice (`"options.music"`:
"Music: {value} %"), and `{name}` the game variable `name` ("Coins:
{pieces}"; 0 as long as it does not exist); `{items[cle]}` is the number of
`cle` items in the inventory ("× {items[cle]}").

**HUD**: a `menus/hud.json` menu is drawn over the game while playing,
without pausing it or taking the keys: texts and images placed by anchor, for
example a coin icon and "× {pieces}" at the top right. Its texts follow the
game variables. `"health_bar": false` hides the engine's health bar there.

```json
{
  "health_bar": true,
  "elements": [
    {"type": "image", "image": "assets/ui/piece.png", "anchor": "top_right",
     "x": -90, "y": 24, "width": 16, "height": 16},
    {"type": "text", "text": "× {pieces}", "anchor": "top_right", "x": -50, "y": 24}
  ]
}
```

**Conditions and navigation**: `if` only shows an element if its condition is
true (`{"check": "saved"}`: there is a save; `{"check": "title_screen"}`: the
game has a title menu; `{"check": "languages"}`: it has several languages).
`hide_if_failed` hides a button whose action failed ("Continue" with a
damaged save); `after` changes its text according to the result
(`{"ok": "menu.saved", "failed": "menu.save_failed"}`). Up and down
(keyboard, D-pad or stick) go through the buttons, sliders, checkboxes and
choices in the order of the list (or of `order`), left and right set a value,
Enter or A confirms. The mouse selects what it hovers over and confirms it
with a click; on a slider, the click sets the value.

An unreadable menu file (invalid JSON) is ignored: the game keeps the
engine's menu. An error in a menu (unknown element type or action…) is
reported in the console, without stopping the game.

## Dialogues and languages {#dialogues-et-langues}

A character talks if they have a "Dialogue" component (key, displayed name)
or the tag `dialogue:<key>`. Enter, Space or the A button near them opens a
bubble; the same key scrolls through the lines.

The lines are in `lang/<language>.json`, one language per file:

```json
{
  "language": "Français",
  "texts": {"Ancien": "Ancien"},
  "dialogues": {"ancien": ["Ah, te voilà !", "Le coffre est dans la clairière."]}
}
```

`texts` translates standalone texts (game title, names): the key is the text
in the default language. The languages offered are those of the manifest's
`i18n` section. The engine's menus are already translated into French,
English, German, Spanish and Italian. These files are filled in **LangEd**
(see [the editor](editeur.md#langed)), without writing JSON by hand.

### Choices, conditions and actions {#choix-conditions-et-actions}

A dialogue can offer the player choices, show a line only under a condition
and run [actions](#actions-sans-script). Its steps are then texts (a line) or
objects:

```json
"marchand": [
  "Bonjour, voyageur !",
  {"text": "Une potion ? Dix pièces.", "choices": [
    {"text": "Acheter", "if": {"if": "pieces", "ge": 10},
     "actions": [{"action": "add", "var": "pieces", "value": -10}],
     "then": ["Merci !"]},
    {"text": "Partir", "end": true}
  ]},
  {"text": "À bientôt.", "actions": [{"action": "set", "var": "vu_marchand"}]}
]
```

| Step | Effect |
|---|---|
| `"text"` | a line |
| `{"text": …}` | a line; `speaker` changes the displayed name, `if` only shows it if the condition is true, `actions` run when the player moves on |
| `{"choices": [...]}` | choices, under the question `text` (or under the previous line); a choice has a `text`, and can have `if` (offered only if…), `actions` and `then` (the lines that follow this choice); the dialogue then resumes after the choices |
| `{"if": …, "then": [...], "else": [...]}` | a branch |
| `{"actions": [...]}` | actions, without a line |

Any step and any choice can end the dialogue (`"end": true`) or continue
with another (`"goto": "key"`). Choices are browsed with up and down
(arrows, D-pad or the gamepad's stick) and confirmed with Enter or A. In
conditions and actions, `"self"` is the character who is speaking:
`{"if": "ecarte", "entity": "self"}` reads their memory. A dialogue that has
nothing to show (all its conditions are false) does not open.

**Languages**: the structure (choices, conditions, actions) is that of the
default language's file. The other languages take up the same structure with
their texts; a missing text is shown in the default language.

These dialogues are built in LangEd, without writing JSON (see [dialogues
with choices](editeur.md#dialogues-a-choix)).

The old format, a simple list of lines, is still valid. An error in a
dialogue (unknown action, choice without text…) is reported in the log,
without stopping the game.

## Sounds {#sons}

- An "Audio Source" component set to autoplay and loop gives the scene's
  music; if the next scene has the same one, it continues.
- Without looping, the sound is played once on arriving in the scene.
- Interface and game sounds are set in the manifest:
  `"sounds": {"menu": "...", "confirm": "...", "dialog": "..."}` (`engine`
  section). The other keys: `jump` (the player jumps), `pickup` (item picked
  up), `checkpoint` (checkpoint reached), `hit` (an entity is hit).
- Some components have their own sound: the Shooter ("Sound", on firing),
  the Attack (when it hits), the Resource deposit (at each gathering
  gesture), the Worker ("Build sound"), the Healer, the Camp ("Alert"). In
  strategy, these sounds are only played if the player sees their source (in
  the view, outside the fog), and the same sound does not play again before
  0.12 s: `self.engine.sound.play_at(path, x, y)` does the same in a script.
- `orvyx.core.sfx` makes sound effects with code (WAV):
  `sfx.write_all(folder)` writes axe, pickaxe, foraging, splash, hammer,
  swords, bow, catapult, horn and healing; the building blocks (`noise`,
  `tone`, `decay`, `lowpass`, `mix`…) make others.

`"font"` (`engine` section) chooses the font of texts: a font name, or a
`.ttf` file of the project (recommended: it travels with the game).

## Particles {#particules}

The "Particles" component emits an effect: fire, smoke, snow, rain, water,
sparks or dust. "Whole screen" covers the visible area (snow, rain);
otherwise the emitter follows the entity, in the Width × Height area.

Choosing the effect in the inspector shows its settings, which you then
change without code:

| Setting | Effect |
|---|---|
| Particles per second | rate (continuous emission) |
| Speed | average starting speed (pixels per second) |
| Direction (°) | average direction: 0 to the right, 90 upward, -90 downward |
| Spread (°) | angle in which the particles leave (0: all in the direction, 360: everywhere) |
| Lifetime (s) | average lifetime |
| Start size, end size | side of a particle, in pixels |
| Start color, end color | colors (the effect keeps its fade-in and fade-out) |
| Gravity | downward acceleration (negative: upward) |
| Emission | continuous, or in bursts: "Per burst" particles every "Burst every (s)" seconds (0: a single burst) |

A setting you do not touch keeps the effect's value; changing the effect
resets all settings to those of the new effect. The settings of a scene's
"Weather" emitter apply to its snow or rain.

Strategy components also emit particles: a Shooter's **Trail** (`fire`: a
flaming arrow, `smoke`: a cannonball's smoke), the Worker's **Build effect**
(a burst at each hammer blow, at the foot of the site) and the Building's
**Burns**: below half its health it is on fire, once destroyed its ruin
smokes for 20 s. In a script, `particles.emit(…, front=(x, y))` draws the
particles at the depth of the point `(x, y)` (in front of the building they
rise from).

On a map, an object (point or area) with the `particules` property also
emits an effect (`debit`: particles per second); `hauteur` (pixels) raises
the emission point on screen, to the top of a chimney for example. In
isometric, particles move on screen: smoke rises straight, snow falls
straight, whatever the map's orientation.

### Preview {#apercu}

The component's **Preview…** button opens a window that animates the effect,
with sliders for width, height, rate, speed, lifetime, sizes and gravity:

- each change applies to the scene at once (the inspector follows), and is
  undone with Ctrl+Z — a slider drag is undone in one go;
- **Pause** freezes the animation, **Replay** starts from zero, **Burst**
  emits a burst right away;
- a "whole screen" effect is shown in a frame the size of the game's view
  (project window, main camera zoom).

The preview simulates the particles exactly like the engine: what you set
there is what you will see in game.

## Weather {#meteo}

A scene's "whole screen" snow and rain are its **weather**. A scene that has
none shows none: in the demo, the snow stops when entering the house and
starts again when leaving.

During play, the weather changes until the next scene change:

- through a map **area**, when the player enters it:

    | Property | Value |
    |---|---|
    | `meteo` | `neige` (snow), `pluie` (rain) or `aucune` (none) |
    | `intensite` | 1: normal (default), 0.5: light, 2: storm (3 at most) |
    | `fondu` | transition duration in seconds (1 by default, 0: immediate) |

- through a **script**:

    ```python
    self.weather("pluie", intensity=2, fade=3)   # a storm arrives in 3 s
    self.weather(None)                           # the weather clears
    ```

Intensity multiplies the effect's rate. Switching from snow to rain makes one
disappear while the other arrives. For a weather to last from one scene to
the next, a script can note it in `self.game` and set it again in its
`start()`.

## Lighting and screen effects {#eclairage-et-effets-decran}

A scene can have its **ambience**: an entity with an **Ambience** component
sets the light and look of the whole image.

| Setting | Effect |
|---|---|
| Ambient light | where no lamp shines: white for broad daylight, dark blue for night, orange for dusk |
| Lamp glow | glow that lamps add to the colors they light (0: none) |
| Vignette | screen edges gently darkened, from 0 to 1 |
| Saturation | 0: black and white, 1: normal, more: brighter colors |
| Contrast, Brightness | 1: normal |
| Tint | color multiplied over the whole image (white: none) |

**Lamps** light the darkened scene:

- an entity with a **Light** component (color, range in pixels, intensity,
  flicker for a flame, offset): the lamp follows it, a torch carried by the
  hero for example;
- a map object (point or area) with the `lumiere` property:

    | Property | Value |
    |---|---|
    | `lumiere` | a color (`#ffb860`) or `oui` for a warm light |
    | `rayon` | range, in map pixels (default: the object's size, at least 64) |
    | `intensite` | 1 by default, up to 3 |
    | `scintillement` | 0 (steady) to 1 (very lively flame) |

The interface (health bars, menus, dialogues) is not darkened. A scene with
no ambience and no lamp is drawn as is, at no extra cost.

A **script** changes the ambience, at once or little by little:

```python
self.ambience({"ambient": "#202848", "vignette": 0.5}, fade=5)   # night falls in 5 s
self.ambience(None)                                              # back to the scene's own
```

## Actions without scripts {#actions-sans-script}

Map areas and [dialogues](#choix-conditions-et-actions) (and soon menus and
the AI) act on the game without scripts, with **actions** written in JSON. A
door, for example, in an area's `action` property:

```json
{"action": "goto", "scene": "scenes/maison.scene", "spawn": "Entrée"}
```

Several actions are written as a list; they run in order.

| Action | Settings | Effect |
|---|---|---|
| `set` | `var`, `value` (true by default), `entity` | changes a variable |
| `add` | `var`, `value` (1 by default), `entity` | adds a number to a variable |
| `toggle` | `var`, `entity` | switches a variable from true to false, or the reverse |
| `goto` | `scene`, `spawn`, `fade`, `fade_color` | goes to a scene, at the map object `spawn`, with a fade (see [Scene transitions](#transitions-de-scene)) |
| `sound` | `path`, `volume` | plays a sound of the project |
| `camera_shake` | `intensity`, `duration` | makes the view shake (see [Camera](#camera)) |
| `remove` | `entity` (the action's own by default) | removes it from the game for good: a picked-up item (see [Saving](#sauvegarde)) |
| `dialog` | `key`, `entity`, `speaker` | opens a dialogue from the language file |
| `open_menu` | `menu` (`title`, `pause`, `options`, or a project menu) | opens a [menu](#menus-a-soi) |
| `close_menu` | `all` | closes the top menu (`all`: all of them) |
| `move` | `entity`, `x`/`y`, `to` or `dx`/`dy`, `keep` | moves an entity; with `"keep": true`, it stays there when you come back to the scene or load the game |
| `weather` | `effect`, `intensity`, `fade` | changes the weather |
| `save` | `slot` | saves the game |
| `quit` | | quits the game |
| `call` | `entity`, `method`, `args` | calls a method of the entity's scripts |
| `emit` | `event`, `args` | publishes an engine event |
| `damage` | `amount` (1 by default), `entity` (the player by default) | takes away health (see [Health and damage](#vie-et-degats)) |
| `heal` | `amount` (full health by default), `entity` (the player by default) | gives back health |
| `new_game` | | starts a new game |
| `load_game` | `slot` | loads the save (defeat menu) |
| `give`, `take`, `use_item` | `item`, `count` | the player's items (see [Inventory](#inventaire)) |
| `buy`, `sell`, `shop` | `item`, `price`, `count`; `items`, `sell`, `title` | buying, selling, shop (see [Money and shop](#monnaie-et-boutique)) |
| `quest_start`, `quest_step`, `quest_done` | `quest`, `step` | the player's quests (see [Quest log](#journal-de-quetes)) |
| `restart` | | restarts the scene, the player healed |
| `continue` | | loads the save |
| `wait` | `seconds` | waits before the following actions (time stops when the game is paused) |
| `graph` | `path`, `event` (`start` by default) | runs a [node graph](#graphes-de-nuds) |
| `boost` | `factor` (2 by default), `duration` (0.3 s by default), `entity` (the player by default) | the player dashes: their speed is multiplied for a short moment |
| `fire` | `entity` (`self` by default) | the entity fires right away with its Shooter component |
| `shooter` | `entity` (the player by default), any Shooter setting (`count`, `spread`, `cooldown`…) | changes the entity's shooting: a power-up picked up |
| `scroll` | `x`, `y` (pixels per second) | changes the view's auto-scroll (0: it stops, for a boss) |
| `spawn` | `prefab`; `at` (map object or entity, `self` by default), `x`, `y` (offset), `name` | makes a copy of an [entity template](#modeles-dentites-et-generateurs) appear |
| `spawner` | `entity` (`self` by default), `run` (`true`, `false` or `"restart"`) | starts, stops or restarts a Spawner |
| `wave` | — | starts the next wave of spawners right away |
| `build` | `prefab`, `entity` (the spot, `self` by default), `free` | builds a tower on a spot, paying for it (unless `free`) |
| `upgrade_tower` | `entity` (`self` by default) | upgrades a built tower, paying for the upgrade |
| `sell_tower` | `entity` (`self` by default) | sells a built tower: part of its price comes back |
| `race` | `run` (`true` by default, or `false`) | starts the [race](#tours-de-piste) (timers at zero) or stops it |
| `effect` | `kind`, `duration` (3 by default), `strength`, `entity` (the player by default) | gives an [effect](#effets): `slow`, `haste`, `poison`, `regen` or `stun` |
| `cure` | `kind` (all without it), `entity` (the player by default) | removes an effect |
| `score` | `points` | adds points to the [score](#score-et-meilleurs-scores) (negative: takes some away) |
| `record_score` | `board` (`main` by default) | puts the score into the high score table |
| `rumble` | `strength` (0 to 1, 1 by default), `duration` (seconds, 0.5 by default) | makes the [gamepad](#manette) rumble, unless the player turned rumble off |
| `difficulty` | `level` (`easy`, `normal`, `hard`) | the computer's level for this game and the following ones (instead of the Camps'); in a title menu, before `new_game`: `[{"action": "difficulty", "level": "hard"}, {"action": "new_game"}]`; the `difficulty` variable gives it |
| `send_units` | `to` (map object), `camp` (2 by default) | sends a camp's combat units to that point, attacking on the way (see [Real-time strategy](#strategie-en-temps-reel)) |

The variables are those of scripts: the game's memory (`self.game`), or an
entity's (`self.state`) when `entity` names it. In `entity`, `"self"` is the
entity the action comes from, `"player"` the player. They are saved with the
game.

**Conditions**: `"if"` on an action only runs it if the condition is true
(otherwise, those of `"else"`):

```json
[{"action": "goto", "scene": "scenes/maison.scene", "if": "cle_trouvee",
  "else": {"action": "dialog", "key": "porte_fermee"}},
 {"if": {"if": "pieces", "ge": 10}, "then": [{"action": "add", "var": "pieces", "value": -10}]}]
```

A condition is a variable name (`"cle_trouvee"`, or `"!cle_trouvee"` for the
opposite), a comparison `{"if": "pieces", "ge": 10}` (`eq`, `ne`, `lt`, `le`,
`gt`, `ge`, `in`), `{"not": …}`, `{"all": [...]}`, `{"any": [...]}`, or an
engine test: `{"check": "scene", "scene": "scenes/maison.scene"}`,
`{"check": "in_zone", "zone": "Pré"}`, `{"check": "saved"}`,
`{"check": "has_item", "item": "cle"}`,
`{"check": "quest_active", "quest": "pont"}` (`quest_done`: finished),
`{"check": "player_near", "distance": 40}` (the player is less than 40 pixels
from the entity; `player_far`: more than), `{"check": "health_below",
"percent": 30}`, `{"check": "waves_done"}` (the last wave is over),
`{"check": "race_finished"}` (the player has crossed the finish),
`{"check": "camp_defeated", "camp": 2}` (this camp has no unit or building
left), `{"check": "controller"}` (a gamepad is plugged in),
`{"check": "has_effect", "kind": "poison"}` (the player has this
[effect](#effets)), `{"check": "has_scores"}` (the high score table is not
empty) and `{"check": "new_record"}` (the last score beats it). AI
transitions also have `sees_player`, `timer` (`seconds`) and `event`
(`event`), see [States and transitions](#etats-et-transitions).

An unknown action or one that fails is written to the console (with the area
it comes from); the following ones run anyway. A script can use them too:
`self.run([...])`, `self.check(condition)`.

### Node graphs {#graphes-de-nuds}

The same actions and conditions, as nodes linked with the mouse in
[LogicEd](editeur.md#logiced): `logic/*.graph` files (JSON). A graph starts
with one or more named **events**; the `graph` action runs one:

```json
{"action": "graph", "path": "logic/porte.graph", "event": "start"}
```

| Node | Ports | Translation |
|---|---|---|
| Event | one output | starting point, named (`start`…) |
| Action | input, output | the action itself (the whole table above) |
| Condition | input, "if", outputs "true" and "false" | `{"if": …, "then": […], "else": […]}` |
| Sequence | input, outputs 1, 2… | the outputs one after the other |
| Wait | input, output | `{"action": "wait", "seconds": …}` |
| Test, Not, All, Any | values | a condition, `not`, `all`, `any`, linked to the "if" of a Condition |

A node reached by two paths is translated twice; a loop is an error. A wait
in a sequence also delays the following outputs. The translation is done on
loading: the game runs ordinary lists of actions, and a modified graph is
reread at the next call.

**Plugging a graph into the game**, without a `graph` action:

- on an **entity**, with the "Logic" component (`graph` setting): the entity
  is the `self` of its actions. Its events:

    | Event | When |
    |---|---|
    | `start` | the scene has just been loaded |
    | `pressed:dash` | the `dash` input action has just been pressed (see [Controls](#commandes)) |
    | `held:dash` | it is held (every frame) |
    | `released:dash` | it has just been released |
    | `enter:Pont`, `exit:Pont` | the player enters the map area "Pont", leaves it |

    During a dialogue or a menu, input actions trigger nothing.

- on a TileMapEd **area**, with the `graphe` property: its `enter` and
  `exit` events run when the player enters and leaves it, like `action` and
  `action_sortie` (which remain valid, alone or with a graph).

In the demo, the hero dashes with Shift (or the B button) thanks to the
`logic/heros.graph` graph: `pressed:dash` → Condition ("not already
dashing") → `set fonce` → `boost` → sound → Wait 0.6 s → `set fonce false`.
The house door is the `logic/porte_maison.graph` graph: `enter` → `goto`.

While the game run with F5 is going, the nodes that have just run **light
up** in LogicEd. [Checking the project](editeur.md#verifier-le-projet)
reports an unknown input action (`pressed:foncer` without a `foncer`
action), a named area that is not in the scene's maps, and an area graph
that is missing or has neither an `enter` nor an `exit` event.

## Scripts {#scripts}

The "Script" component gives a `.py` file of the project. It defines a class
derived from `Behaviour`; the engine calls its methods:

```python
from orvyx.runtime.script import Behaviour


class Coffre(Behaviour):
    def on_interact(self, player):          # Action key in front of the entity
        if self.state.get("ouvert"):
            self.say("Le coffre est vide.")
        else:
            self.state["ouvert"] = True     # kept if you come back
            self.burst("étincelles")
            self.say("Tu trouves une épée !")
        return True                         # the script took care of it
```

| Method | Called when |
|---|---|
| `start()` | the scene starts |
| `update(dt)` | every frame (not during pause) |
| `on_interact(player)` | the player presses Action in front of the entity |
| `on_zone_enter(zone)`, `on_zone_exit(zone)` | the entity enters an area, leaves it |
| `on_collision(other)` | the entity touches a wall or another entity |
| `on_dialog_end(key)` | a dialogue of the entity closes |
| `stop()` | the scene ends |
| `on_reload()` | the script's file has just been modified and reread (see below) |

Shortcuts: `self.say(...)`, `self.talk(key)`, `self.burst(effect)`,
`self.emit(effect)`, `self.weather(weather)`, `self.play_sound(file)`,
`self.move_to(x, y)`, `self.find(name)`, `self.player`, `self.text(key)`,
`self.run(actions)`, `self.check(condition)`, `self.pressed(action)`,
`self.held(action)`. `self.state` is the entity's memory, `self.game` the
game's (quests); "New game" clears them. The save keeps them, provided you
store simple values in them: numbers, texts, `True`/`False`, `None`, lists
and dictionaries. Anything else (an entity, a Python object) is not saved,
with a warning in the console. A script can import its neighbors from the
same folder.

An error in a script is written to the console (file and line) and only
stops that script; the game goes on. The details of the classes are in the
[engine API](../api/runtime.md).

### Editing a script while the game is running {#modifier-un-script-pendant-que-le-jeu-tourne}

When a `.py` file of a scripts folder is saved, the game run with F5 rereads
it in less than a second, without restarting:

- the behaviours of that script are replaced by the new version;
- they keep their attributes (`self.compteur`…) and their `self.state`;
- `start()` is not called again, `on_reload()` is;
- a modified neighboring module (`outils.py`) makes the folder's scripts be
  reread;
- a script stopped by an error resumes as soon as it is fixed.

If the new version contains an error, the old one keeps running and the
error is shown in the console. The `lang/*.json` files are reread in the
same way: a corrected line shows at the next dialogue.

An exported game does not watch its files.

## Screenshots {#captures-decran}

`orvyx.runtime.capture` plays the game for a few seconds, without opening a
window, and saves the image as PNG (documentation images, tests):

```python
from orvyx.runtime import capture
from pyglet.window import key

capture.capture("mon_jeu", "village.png", seconds=2, actions={
    0.1: lambda engine: engine.input.on_key_press(key.ENTER, 0),   # "New game"
})
```

Without a screen (server, continuous integration), drawing is done off-screen
through EGL; you only need to import `orvyx.runtime` before
`pyglet.window`. Isometric maps are captured in the same way.
