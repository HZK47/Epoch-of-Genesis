# Civilization, Dimensions & Genesis — pack structure and integration

> **Historical design snapshot — current project: Epochs of Genesis.** Read [owner decisions](../decisions/OWNER_DECISIONS.md) and the [development constitution](../DEVELOPMENT_CONSTITUTION.md) first. OD-001–009 override conflicting fixed-count, client-testing, performance-cut, publication, localization and approval provisions; OD-009 supersedes the second-language portion of OD-008 and requires English only in current scope. Current execution and acceptance criteria are in the updated `csv/plan.csv`, `csv/requirements.csv` and `csv/tests.csv`. Original design text below is retained for provenance.

Dec 12, 2026 · @Henry

This doc turns the pack design into rules, eras, systems and mod integrations. It is the reference for building the pack: configs, KubeJS scripts, quests and multiblocks follow it.

**State of the pack (12 December 2026):** 1,378 mods (including nearly all of ATM10's), all on by default. FE is the only energy unit, Better Combat the only combat system and Lightman's Currency the only currency. Numbers marked *proposal* are starting values for playtests. Mod facts come from the research log and sources at the end; the full list, with each mod's role, is in the mod manifest.

**Order:** rules and units → eras I–VIII → cross-cutting systems → realms → elements and the dragons → combat and magic → gear and replication → per-mod integration → civilisation and colonies → megaprojects → story and release → manifest and status → research and sources.

## Pack skeleton

The pack runs on eight eras. Three career lanes run through every era: Steward (colony, building, food, trade), Engineer (industry, power, logistics) and Adventurer (realms, combat, magic). Each era has one entry gate and one exit milestone; inside it, a player can progress in any lane. Every major mod has exactly one home era where it is introduced, and it stays useful afterwards.

| Era | Entry gate | Steward lane | Engineer lane | Adventurer lane | Exit milestone |
| --- | --- | --- | --- | --- | --- |
| I Settlement | None | MineColonies Town Hall, builder, farmer; Farmer's Delight; Serene Seasons; Handcrafted, Supplementaries | Create kinetics (andesite), Sophisticated Storage, Functional Storage | Overworld structures (YUNG's, Dungeons and Taverns), Better Combat, Combat Roll, Apotheosis World Tier 1, Iron's Spells scrolls, first Discipline | Settlement founded |
| II Industrialization | Settlement founded | University research, Trade Post markets, Lightman's Currency, CreateColonies | Create brass, trains and packages; Immersive Engineering steel and wires; Mekanism ×2×3 processing; Powah; Pipez, Laser IO | Tier I realms (Nether, Aether, Tropics, Undergarden), elemental reactions, Ars Nouveau, Occultism basics | 3 Tier I Eyes + electric grid demonstrated |
| III Dimensional science | 3 Tier I Eyes | Expedition Kits, colony guards for anchors, style packs | AE2, Mekanism ×4×5 and fission, Modern Industrialization, PneumaticCraft drones, CC: Tweaked, Integrated Dynamics, GregTech Modern | Tier II–IV realms, Gadget Belt, hazard meters, hybrid Discipline, Cataclysm and BOMD bosses | 12 Eyes and the End portal |
| IV End conquest | 12 Eyes | Colony trophies, End outposts | Draconic Evolution energy cores; End-grade tools | Reworked Ender Dragon; Terminite | Authentic Dragon victory |
| V Convergence | Dragon victory | Colony Seal (level-5 crafter) | Mineral trios, alloys, Fused Alloys, Mekanism SPS antimatter, Concordium, Draconic fusion | Return chapters in every realm; Primordial ritual and the 256 dragons | First Primordial victory (Core) |
| VI Genesis | Primordial Core | Civic projects | Primordial Forge, Genesis Core, High-Range Power Bus, first Stellar Tokamak | Primordial modular gear, Hearts | First Stellar Tokamak online |
| VII Matter and life | Genesis Core | Colony biotech services | Replicator, Bio-Spawner, Neural Imprinter, HNN Primordial model | Apex re-fights | Working replication and synthesis plants |
| VIII Mature civilization | Both plants running | Megacity milestones, monuments (x7–x9 compressed blocks) | Fusion parks, orbital branch (Ad Astra) | All 256 dragons, tournaments | Open-ended |

## Integration rules

Ten rules tie the pack's 1,378 mods together. Every later mechanic follows them, and the KubeJS scripts that implement recipes are reviewed against them.

1. **Gate with ingredients, not hidden stages.** A recipe is gated by needing a material from the right era or realm, so the player can always see in EMI what is missing. The only invisible check is ledger authority (Eyes, first clears, the Core).
2. **Tier material tags.** Each realm's native materials are grouped in `#pack:tier1_materials` to `#pack:tier4_materials`. Before the Dragon, cross-mod gates ask for "any material from tier N", never a specific realm, so the 256 routes stay open.
3. **One canonical item per material.** Equivalent ingots, dusts and plates are unified on `c:` tags (Almost Unified), and every machine outputs the canonical item. Different materials are never merged just because they look alike.
4. **One yield ladder.** Ore multiplication follows the era, whatever mod does it (table below). A cheaper route in one mod never skips another mod's step.
5. **One energy currency.** FE is shared. Every conversion between energy types loses at least 10%, so no loop between mods can create energy.
6. **Every cross-mod recipe has an alternative.** Where a recipe asks for a specific mod's machine, a second mod can make the same thing, unless the machine *is* the point (Draconic fusion, the Infusion Altar).
7. **Choice where it matters, one owner where it doesn't.** Everyday jobs (storage, transport, power, processing, chemistry, crafting automation, logic) get 2–5 mods, each with its own focus: simplicity, space, scale or automation. Infrastructure and signature systems keep one owner: recipe viewer (EMI), claims (FTB Chunks), quests (FTB Quests), combat system (Better Combat), currency (Lightman's) and each megaproject.
8. **Renewables after discovery.** A Mystical Agriculture seed or Productive Bees comb for a resource needs that resource's own storage block, so nothing renewable comes before its first real acquisition.
9. **Difficulty is chosen, not imposed.** Apotheosis World Tier (difficulty and loot) is player-selectable, capped by the player's highest Eye tier.
10. **No orphan items.** Every pack item has at least one sink outside its own crafting chain. The usage index checks this on every build.

### Ore yield ladder

| Era | Target yield per ore | Routes (any one) |
| --- | --- | --- |
| I | 1–1.5× | Smelting with Fortune, Create crushing wheels |
| II | 2× | IE crusher, Mekanism Enrichment Chamber, Create milling chains |
| III early | 3× | Mekanism purification, Immersive Engineering crusher byproducts |
| III late | 4× | Mekanism chemical injection plus Mekanism Elements byproducts |
| V | 5× | Mekanism crystallisation chain |

Native recipes are tuned to these targets; each mod's default yields must be checked in the pinned build.

## Units of measurement

Every number a player reads uses one unit per quantity. Where a mod has its own unit, the pack sets it to show the standard one, or converts at a fixed rate with a loss. Real SI units appear only in design maths and on science displays (the tokamak panel, the collider monitor), and there the FE figure always follows.

| Quantity | Pack unit | How it's written | Other units in the pack and what happens to them |
| --- | --- | --- | --- |
| Energy | FE | kFE, MFE, GFE, TFE | Mekanism shows FE (its energy-unit setting). Draconic Evolution's OP and Ender IO's µI count one to one as FE. GregTech and Modern Industrialization run at 1 EU = 1 FE and are relabelled FE. AE2 shows FE (its power-unit setting) |
| Power | FE/t | Always per tick, never per second | None |
| Rotation | SU and RPM | Create's own units | Turns into FE only through an alternator |
| Fluids and gases | mB | 1,000 mB = 1 bucket | Mekanism chemicals are in mB too |
| Amount of substance | mol | 1 item = 1 mol; 1,000 mB = 1 mol | Recipes balance atoms in mol |
| Machine temperature | K | Kelvin | Mekanism's temperature unit set to K for reactors, boilers and the cryoplant |
| Body and weather temperature | °C | Celsius | Cold Sweat's display set to Celsius; pack configs written with "units": "C" |
| Pressure | bar | bar | PneumaticCraft already uses bar |
| Radiation | Sv, Sv/h | Dose, dose rate | Mekanism's own unit |
| Magnetic field | T | tesla | Tokamak and collider panels only |
| Particle energy | GeV | giga-electronvolts | Collider monitor only |
| Distance | block | 1 block = 1 m | None |
| Time | t, s | 20 t = 1 s | Machines in ticks, player text in seconds |
| Item flow | items/s | per second | None |
| Money | Lightman's coins | Coin value | The only currency |
| Magic | Each system's own | Iron's mana, Ars Source, Botania mana, LP | Only Ars Source converts to FE; the rest never do |

**Fixed conversions.** OP, µI and EU are FE under another name and count 1:1. Every conversion between different forms of energy (rotation, steam, Source) loses at least 10%, so no loop makes energy.

| From → to | Rate | Notes |
| --- | --- | --- |
| FE ↔ OP, FE ↔ µI | 1 : 1 | Same unit under another name |
| FE ↔ Mekanism J | 1 FE = 2.5 J | Mekanism's internal rate, left as its authors set it and never shown |
| SU → FE | Crafts & Additions alternator, 75% | The mod's default |
| FE → SU | Electric motor | Mod default |
| FE ↔ Ars Source | 250 FE → 1 Source; 1 Source → 150 FE | The Source Condenser rates from the energy section |
| Real joules → FE | 1 J = 2.5 FE | The pack's physics scale for chemistry and megaprojects |
| EU ↔ FE (GregTech, Modern Industrialization) | 1 : 1 | Set in each mod's config, so it is the same unit, relabelled FE |
| AE ↔ FE (AE2) | AE2's own rate | Internal only; AE2's display is set to FE |
| Steam → FE | IE and Mekanism turbines | Each mod's own rate |
| FE → High-Range Bus | Bus–FE Bridge, 5% loss | Bounded per tick; carries power above the int limit of one FE call |

**Physics scale.** Real-world energy enters the pack at 1 real joule = 2.5 FE; the energy ladder and every megaproject figure use this scale. It is not Mekanism's rate, which counts 2.5 of its own joules per FE. Mekanism's joules stay hidden behind the FE display.

**Display rules.**

- SI prefixes and three significant figures: 1.25 GFE/t, not 1250000000 FE/t.
- Scientific notation only above TFE, as with the x9 compressed blocks.
- No screen shows any energy unit but FE. A pack language resource pack relabels EU, OP and µI as FE wherever a mod reads them from its language file; any label written into a mod's code goes on a fix list for a small client patch.
- Science displays show the real quantity first, then FE: "3.7 GW fusion · 1.2e8 FE/t net".

**Settings to ship.** Mekanism: energy unit FE, temperature unit K. Cold Sweat: Celsius for every player, configs in C. Jade and the Grid Analyzer: FE. Modern Industrialization: forgeEnergyPerEu = 1. GregTech: both converter ratios = 1. AE2: power unit FE, shipped as the default client setting. The language pack: EU, OP and µI shown as FE.

## Pack systems that run on mods

Several systems the design meant to write in Java now run on mods that already exist for NeoForge 1.21.1. The pack writes its own code only where no mod does the job: the Primordial Dragon (256 variants and their drops), the Perfect roll in the Bio-Spawner, the Federation charters and the Wards.

| System | Runs on | What the pack still writes |
| --- | --- | --- |
| Megaprojects: tokamak, collider, linac, dam, cryoplant | Custom Machinery, with its Create, Mekanism and PneumaticCraft add-ons | KubeJS formulas for fusion power, Q and beam energy; Structurize blueprints so colonies can build the shells |
| Replicator and Bio-Spawner | Custom Machinery machines | KubeJS: template copy, energy cost by item value, the Perfect roll |
| Era VII–VIII crafting and singularities | Extended Crafting, automated by Applied Extended Crafting | Recipes only |
| Realm minerals, alloys, compressed x1–x9 | KubeJS startup scripts; KubeJS Mekanism for infusions; AllTheCompressed for vanilla blocks | Textures, tags, unification |
| Heat and cold | Cold Sweat | Temperature values for every realm biome |
| Radiation | Mekanism radiation | Nothing new |
| Rift Incursions | The Hordes | Horde pools per realm tier; the scheduler fires them |
| Contract Board | Bountiful | Bounty pools per realm, paid in Lightman's coins |
| Parry and posture | Shield Parry (on test) | Timing windows tuned to the Disciplines; own code only if it clashes with Better Combat |
| Dash | ParCool's dodge, unlocked by Project MMO agility | Mastery tiers from the Practice table |
| Grapple | Grappling Hook Mod in Eras I–III | The Grapple Coil gadget later |
| Realm and Primordial spells | KubeJS Iron's Spells | Spell data |
| Boss rewards | Eternal Hunts soul crystals; Apotheosis invaders, with Iron's Apothic Invaders | Loot tables in LootJS |

Late-game content added alongside these engines: Ender IO: Evolution (Era VII conduits and machines), Twilight Endgame (a final Twilight Forest boss), Not Enough Glyphs and Ars Énergistique (Ars Nouveau source in AE2). Numismatics is dropped so the pack has one currency.

## Settled decisions

**One currency.** Lightman's Currency is the only coin. Bountiful bounties, the MineColonies Trade Post, Federation taxes and player shops all price in it. Numismatics is out of the pack.

**Three progression layers, each with one job.**

- **Project MMO:** what you can do. Skills grow by practice and unlock gear, abilities and machines.
- **Pufferfish's Skills:** which build you choose. Discipline trees and the Iron's and RPG class trees.
- **FTB Quests:** where you are in the story. Chapters, era gates (FTB Teams team stages) and rewards.

No layer repeats another: a Pufferfish node never asks for a Project MMO level that a quest already checks.

**Clutter rules.**

- Everyday jobs get 2–5 mods with different focuses (focus map below). A mod that does the same job with the same focus as one already in the pack is a duplicate and is cut. Niche systems such as the tokamak or the collider get one build each.
- Client-only visuals are on by default; the Potato and Low presets switch the heavy ones off.
- Duplicate ores and ingots are unified by tag in KubeJS and hidden from the recipe viewer.
- A mod with no role in a design section, quest or recipe tree is cut at the next audit.

**Focus map.** Each everyday job and the mod that leads each focus:

| Job | Simplicity | Space and density | Scale | Automation and depth |
| --- | --- | --- | --- | --- |
| Storage | Sophisticated Storage, Storage Drawers | Functional Storage (compacting), Colossal Chests | Refined Storage | AE2 with Extended AE and MEGA Cells |
| Item and fluid transport | Pipez | Laser IO | XNet, Create trains and packages | Modular Routers, Integrated Tunnels |
| Power generation | Powah | Create with Crafts & Additions | Mekanism, Extreme Reactors | Immersive Engineering grids, Draconic reactor |
| Energy distribution | Pipez, Mekanism cables | Immersive Engineering wires | Flux Networks with More Flux Storage, High-Range Power Bus | Applied Flux (power through AE2) |
| Ore processing | Create crushing | Immersive Engineering | Mekanism ×2 to ×5 | GregTech, Modern Industrialization |
| Chemistry | Create: Chemistry | Mekanism Elements | Create: The Factory Must Grow, GregTech | Azeotrope (labelled real recipes), Mekanism chemical lines |
| Crafting automation | Create mechanical crafters | Extended Crafting | Refined Storage autocrafting | AE2 autocrafting |
| Logic | Project Red gates | Create: Circuits | Integrated Dynamics | CC: Tweaked |

Storage also has a dimensional focus (Ender Storage, DimStorage, EnderDrives) and pocket rooms (Compact Machines). Smelting runs from Iron Furnaces in Era I, kept fast by FastFurnace, up to Mekanism and Immersive Engineering furnaces.

## Flux Networks and the shared battery

Flux Networks moves FE wirelessly through plugs (energy in) and points (energy out), and its own Flux Storage blocks hold a buffer for the whole network. Those blocks stay small next to late-game power, so on their own a network has no truly big shared battery.

**The fix: More Flux Storage.** It adds Flux Accessors, a third kind of connection that joins a big storage block to the network as its battery:

- a Draconic Evolution energy core (Era IV onward, the largest storage in the pack);
- a Mekanism Induction Matrix (Era III onward, scalable by cells and providers);
- Applied Flux storage inside AE2.

Every plug fills that battery first, and every point draws from it, so one core can serve a base, its colonies and a megaproject site across dimensions. Transfers stay in FE, and loads above one int-sized call per tick go through the High-Range Power Bus.

## Era I — Settlement

Era I teaches the three lanes with cheap, forgiving systems and ends when the player has a town, a working machine and a combat identity. There is no gate to enter it.

**I-1 Founding Charter.** MineColonies' native Supply Camp and Town Hall start the colony. Placing the Town Hall gives the Codex (the pack journal) and opens the Founding quest chapter.

- Claims: MineColonies protects the colony area natively; FTB Chunks handles every other claim. A player cannot place an FTB Chunks claim inside another player's colony border.

**I-2 First Discipline.** The Discipline Altar is cheap in Era I (planks, copper, a book). The first sigil is free from the Codex, and any of the 8 can be chosen.

- The first swap is free; later swaps have a 10-minute cooldown.
- Sigil upgrades come later, one per tier of Eyes earned.

**I-3 Seasons and food.** Serene Seasons sets which crops grow in each season, and Farmer's Delight supplies the meals.

- Colony farmers plant by season; out-of-season crops need a greenhouse.
- Farmer's Delight meals are tagged as the colony's top-quality food (*proposal*, via MineColonies food tags), so cooking matters to citizens' happiness.

**I-4 First processing.** Create's andesite age (press, mixer, crushing wheels) is the first automation. Crushing yields 1–1.5× under the ladder.

- Milestone check: any Create machine processes 64 items.

**I-5 Storage.** Sophisticated Backpacks and Storage cover personal and chest storage; Functional Storage covers bulk drawers and compacting. Storage Drawers adds plain drawers, Colossal Chests big storage with no power, and Tom's Simple Storage the first item network before AE2 or Refined Storage.

**I-6 Combat start.** Better Combat movesets and Combat Roll are active from day one. The pack's elite rule uses Apotheosis' native Apothic Elites, configured to about 3% of hostile spawns, instead of a custom system.

- Apotheosis World Tier is locked at 1 until the first Eye.

**I-7 Magic start.** Iron's Spells scrolls appear in Overworld loot (native), and Ars Nouveau starts from its novice spellbook and native source generation. An Arcanist can play a full Era I with scrolls and novice glyphs.

**I-8 Travel start.** Waystones generate in villages. A jump costs XP by distance plus FE from a Waystone Capacitor, has a cooldown, and stays inside one dimension until Era III (see Travel network).

- Pack rule: a waystone only links to dimensions where the player has walked in themselves (Codex discovery), and interdimensional jumps need a mastered Eye of that realm from Era III on.

**I-9 Death and recovery.** Corpse keeps the inventory in a lootable body that does not despawn. Comforts sleeping bags let expeditions skip the night without moving the spawn point.

**I-10 Building start.** Structurize's scan tool, Handcrafted, Supplementaries and Chipped work from day one. Building Gadgets 2 arrives in Era II, when FE exists.

**I-11 First trade.** Villagers trade natively; cured zombie villagers can be hired at the colony Tavern; the Wandering Trader sometimes sells a survey map.

**Exit — Settlement founded:** Town Hall at level 2, one Create machine has processed 64 items, and a Discipline sigil is equipped. This opens Codex chapter II.

## Era II — Industrialization

Era II turns the settlement into an economy: electricity, steel, trains, markets, and the first four realms. It ends with three Tier I Eyes and a demonstrated power grid.

**II-1 Electric grid milestone.** The pack's handheld Grid Analyzer reads any connected FE network. The milestone counts when at least 1,000 FE/t (*proposal*) flows into storage for 60 seconds, from any mod: IE generators, Powah, Mekanism heat generators, or a Create alternator.

**II-2 Tier I realms are open.** The Nether, the Aether, Tropicraft and the Undergarden keep their native portals and have no pack gate. First entry to each realm is logged in the Codex, which also enables waystone links there (I-8).

**II-3 Tier I Eyes.** An Eye is granted only by the realm's Conquest or Survey objective and recorded in the ledger. It displays in the Eye Reliquary, which can re-issue a lost Eye from the ledger.

**II-4 Supply contracts (Create 6 ↔ colony).** Create 6 added packagers, cardboard packages, frogports, postboxes, stock links, stock tickers and redstone requesters, and trains can deliver packages. The pack connects these to MineColonies:

- A **Contract Board** at the colony Warehouse lists the colony's open requests, each with a Create package address.
- A player's stock ticker or redstone requester fills a request by sending a package to the colony postbox.
- The colony pays in Lightman's Currency coins at the Trade Post's price plus 10% (*proposal*).
- Guard: payment is made only for items the colony requested *and* consumed, and the colony never sells the same item back below that price, so there is no buy-and-resell loop.

**II-5 Trains and outposts.** Create trains with package schedules link the colony to mines, farms and realm outposts. Train stations are allowed inside colony borders.

**II-6 Steel.** IE's blast furnace and arc furnace, Mekanism and Modern Industrialization all make steel, unified on `c:ingots/steel`.

**II-7 Ore ladder 2×.** The IE crusher and Mekanism's Enrichment Chamber bring doubling.

**II-8 Elemental reactions.** After the first Tier I Eye, the Codex teaches the seven elements and their reactions. Mobs in Tier I realms carry their realm's element (Nether: Fire; Aether: Shock; Tropics: Nature; Undergarden: Corruption).

**II-9 World Tier 2.** Apotheosis World Tier 2 becomes selectable after three Tier I Eyes. Each later tier of Eyes unlocks one more (see the World Tier table in the cross-cutting specs).

**II-10 Magic deepens.**

- Ars Nouveau's apprentice book needs any `#pack:tier1_materials` item.
- Iron's Spells inscription opens custom spellbooks.
- Occultism's first spirits give the Steward lane magical workers as an alternative to machines.

**II-11 Building tools.** Building Gadgets 2 (FE-powered) and Structurize's shape tool arrive with electricity.

**II-12 Player markets.** Trade Post buildings and Lightman's Currency shops let players sell to each other. Replicated and synthetic goods later carry a visible provenance tag.

**Exit — Industrialized:** three distinct Tier I Eyes plus the grid milestone. This opens the tier gate to Tier II.

## Era III — Dimensional science

Era III is the long middle of the pack: Tiers II–IV, digital storage, programmable automation, gadgets and the hazard system. It ends when 12 Eyes open the End portal.

**III-1 One tier gate for every realm.** Realms are entered in very different ways: a diamond thrown into a Twilight pool, an ender pearl into a beehive, standing on bedrock for Voidscape, an hourglass for Chrono Dawn. Rather than patch each one, the pack cancels the dimension change itself (NeoForge's dimension-travel event; *verify* the exact event in the pinned build) when the player lacks three Eyes of the previous tier.

- The player sees a Codex message naming the missing Eyes. Nothing is consumed.
- Mounts, minecarts and thrown items crossing alone are checked against their rider or owner.

**III-2 AE2 gate.** The ME Controller needs four `#pack:tier2_materials` items, so digital storage arrives with Tier II from any of the four Tier II realms.

**III-3 Gadget Workbench.** Needs a Tier II material plus an advanced circuit (Mekanism *or* IE, rule 6). Gadgets and the Heat meter start here (combat design doc).

**III-4 Hybrid Discipline.** The first Tier III Eye opens the second sigil slot.

**III-5 Hazard meters.** All eight meters switch on as realms require them (spec in the cross-cutting section).

**III-6 Expedition Kits.** A colony crafter makes kits through MineColonies' datapack crafter recipes, which support a minimum building level. Kit contents: food, light, a return waystone charge and the realm's hazard consumable.

- Level 3 crafter: Tier II kits; level 4: Tier III; level 5: Tier IV (*proposal*).

**III-7 Programmable automation.**

- PneumaticCraft drones run remote jobs, and their programs can now branch on the dimension they are in.
- CC: Tweaked computers with Advanced Peripherals read every pack machine (rule: peripherals everywhere).
- Integrated Dynamics gives a visual-logic alternative for players who do not code.

**III-8 Stealth gets real tools.** Deeper and Darker's 1.4 update overhauled the Otherside and added a `dampens_vibrations` armour tag for other mods. The pack puts Hush alloy armour and Echo Damper users in that tag. Engineers have an alternative too: Pneumatic Armour can hack sculk sensors, disabling them for 10 seconds.

**III-9 Structure bosses.** Cataclysm bosses cap damage per hit, punish ranged camping and can disable flight. The pack keeps this: the Codex warns Skyknights before they enter those arenas, and posture windows are the intended way in.

**III-10 World Tiers 3 and 4.** Unlock with the first Tier II and Tier III Eyes.

**III-11 Ore ladder 3× then 4×.** Mekanism purification, then chemical injection.

**III-12 Fission and waste.** Mekanism fission arrives here. Its waste has a pack sink: radioactive waste becomes a reagent for Genesis-era containment parts, so it is never just stored forever.

**III-13 Twilight Forest stays itself.** Its native progression locks (curses on regions until the right boss falls) are kept untouched. The pack only adds the Eye at the Snow Queen and the castle vault.

**Exit — Dimensional mastery:** 12 Eyes, 3 per tier, placed in the stronghold frame. The portal side for each tier lights as its three Eyes go in.

## Eras IV–V — End and Convergence

Era IV is one great fight and the tools it unlocks. Era V is the pack's metallurgy finale: 48 minerals, 16 alloys, Concordium and the Primordial ritual.

### Era IV — End conquest

**IV-1 The reworked Ender Dragon.** The fight stays recognisable, rebalanced for Tier IV gear:

- Crystal towers keep their beams, telegraphed by a visible charge-up.
- The perch phase gains a posture bar; breaking it gives a 4-second damage window.
- Knockback cannot throw a player off the island to a certain death; Void Tether covers the rest.
- Repeat fights use the vanilla respawn ritual and give vanilla-style rewards only.

**IV-2 Authentic victory and participation.** Credit goes to every player within 128 blocks who dealt damage, healed or tanked in the last 60 seconds (*proposal*). Each gets the ledger entry, and Draconic Evolution's Dragon Heart on their own first victory (*verify* DE's native drop in the pinned build).

**IV-3 End-grade tools.** The Riftbreaker pickaxe is made only from End and earlier materials (Draconium, End stone, Dragon's Breath, chorus). It mines everything tagged `#pack:needs_end_grade_tool`: Terminite and the realm minerals.

**IV-4 Terminite.** Generates only on the outer End islands, in End stone (*proposal*: 3–6 veins per chunk).

**IV-5 Return chapters open.** Each realm's Codex page gains a post-Dragon chapter. The Survey Scanner now marks mineral sites: veins, budding blocks and catalyst sources.

**IV-6 World Tier 5.** The top Apotheosis World Tier becomes selectable after the Dragon.

**IV-7 Draconic Evolution's ladder.** Draconium and the Wyvern tier fit late Era III. The Awakened tier needs the Dragon Heart, so it lands here. Draconic energy cores become an alternative to Mekanism's Induction Matrix.

**Exit — Dragon slain:** authentic victory recorded in the ledger.

### Era V — Convergence

**V-1 Mineral trios.** Each realm has an ore vein, a crystal grown on a budding block, and a catalyst harvested with the Field Extractor (design doc). Crystal outposts need random ticks, so they run when a player is near or under a Live loader.

**V-2 Realm alloys.** One structural ingot, one crystal shard and one catalyst make one alloy ingot (*proposal*). This counts as the capability milestone "realm metallurgy", and any of these machines can do it:

- IE Arc Furnace
- Mekanism Metallurgic Infuser, with the catalyst processed into an infusion type
- Immersive Engineering Arc Furnace
- Create mixing at superheated level

**V-3 Fused Alloys.** One Terminite ingot and one realm alloy ingot, at superheated or arc-furnace level, make one Fused Alloy ingot.

**V-4 Concordium.** Fused in Draconic Evolution (Wyvern-tier injectors) from three inputs. One ingot = 9 nuggets; a dragon needs 16 nuggets (2 ingots).

- **An Awakened Draconium ingot:** proves the Dragon.
- **A Mekanism antimatter pellet:** proves top industry. The SPS is Mekanism's only antimatter source, turning polonium into antimatter at no more than 2 mB/t; a pellet needs 1,000 mB. Each pellet therefore takes at least 500 ticks (25 seconds) of a maxed SPS, plus the fusion-level power that runs it.
- **A Colony Seal:** proves a grown colony (V-5).

**V-5 Colony Seal.** MineColonies' datapack crafter recipes take a minimum building level. The Seal is a level-5 Mechanic recipe (*proposal* ingredients: a gold block, a Farmer's Delight feast and a colony-made gear part). Only a developed colony can make it, but any colony style can.

**V-6 Evolved Ghast Tear.** On Mystical Agriculture's Infusion Altar, whose recipes take one altar item and up to eight pedestal items: a Ghast Tear on the altar, two catalysts from each tier on the pedestals.

**V-7 Primordial fusion.** In Draconic Evolution's Fusion Crafting Core: the tear in the core; four Fused Alloy blocks (one per tier) and four Concordium nuggets in eight injectors. About 1 billion FE per crystal (*proposal*).

**V-8 Ritual validation.** Four identical Primordial Crystals on the exit portal. The player who places the last crystal is the summoner and must hold ledger mastery of all four realms in the crystal. Bought or traded crystals work only for someone who has earned those realms.

**V-9 Fight and drops.** As in the design doc: four modules, five phases, Aspects per kill, Hearts from nine Aspects, the Core on a first victory.

**Exit — Convergence:** first authentic Primordial victory; the Core unlocks the Primordial Forge.

## Eras VI–VIII — Genesis, matter and life, mature civilization

After the Primordial Dragon the pack stops gating and starts offering: new verbs (forging, replication, synthesis), then open-ended civilisation goals.

### Era VI — Genesis

**VI-1 Primordial Forge.** A multiblock (Forge Core, Primordial Casing, Forge Vent) that makes weapon and armour frames from Primordial Scales and Fused Alloys. Every frame has three alloy-core sockets and one Heart socket.

- Respec: cores can be removed at the Forge, losing 10% of their materials (*proposal*), so builds can change but not for free.

**VI-2 Genesis Core.** Made by a level-5 colony Mechanic from the Primordial Dragon Core, four Fused Alloy blocks and a Concordium ingot. The colony must have completed the custom University research "Convergence Theory" (MineColonies research datapacks; *verify* that crafter recipes can require a research). This makes Genesis a joint work of the Adventurer and Steward lanes.

**VI-3 High-Range Power Bus.** Carries power above what the standard FE interface handles per call. NeoForge 1.21.1's energy interface passes `int` amounts, so the most one call can move is 2,147,483,647 FE.

- The bus stores balances in 64-bit integers with exact rounding, and never relies on wraparound.
- Each Bus–FE Bridge moves at most one int-sized transfer per tick to ordinary machines. Large consumers use several bridges or a native bus port.
- Cable tiers (*proposal*): 10⁹, 10¹⁰ and 10¹¹ FE/t.

**VI-4 Stellar Tokamak (first build).** A 40-block ring with NbTi magnets and tungsten walls burns Mekanism deuterium and tritium for about 1.2e8 FE/t net. Bigger rings and Era VIII magnets scale it up to 7.8e9 FE/t; the Megaprojects section has the full table.

- Heat must be removed through Rime plating or coolant loops.
- Overheating escalates through warnings to an automatic shutdown (SCRAM).
- Casing damage from neglect is repairable. The reactor never explodes while unloaded or offline.

**Exit — Genesis:** a Stellar Tokamak delivers power for 10 continuous minutes.

### Era VII — Matter and life

**VII-1 Replicator in practice.** The energy-only Replicator from the design doc, calibrated against the Stellar Tokamak: a copy costs at least 3× the marginal energy of the best factory route. Factories stay the bulk path; replication covers what factories cannot make.

**VII-2 Bio-Spawner, Neural Imprinter and Perfect generations.** As specified in the design doc. The weighted entity caps (ordinary 1, elite 3, miniboss 10, boss 40) count against the owner's loader budget.

**VII-3 Primordial predictions.** The single Primordial Data Model gains coverage from Aspects, and the Loot Fabricator produces Aspects and Scales for any covered combination.

**VII-4 Colony biotech services.** Scrap classes become colony inputs: a level-4 colony Alchemist turns biomass into fertiliser and food additives, and neural scrap into training items (crafter recipes, *proposal*).

**VII-5 Provenance.** Replicated and synthetic items carry a visible provenance line. Markets and tournaments can filter on it.

**Exit — Matter and life:** one replicator and one synthesis chamber have each completed 100 jobs.

### Era VIII — Mature civilization

**VIII-1 Monuments.** Structures built from x7–x9 compressed blocks can be registered in the Codex as monuments, which gives a milestone and a map marker. They are the visible proof of a civilisation's scale.

**VIII-2 Megacity milestones.** Colony targets (*proposal*): 100, 250 and 500 citizens, and every building type at level 5.

**VIII-3 Bestiary.** Milestones for 16, 81 and 256 Primordial dragons defeated.

**VIII-4 Tournaments.** Arena Cores host duels and brackets under the PvP ruleset, with provenance filters.

**VIII-5 Fusion parks.** Several Mekanism fusion reactors and Stellar Tokamaks share a High-Range Bus.

**VIII-6 Orbital branch.** Ad Astra planets and stations add orbital solar and logistics. An Orbital Downlink (pack block) feeds the bus. Nothing on Earth requires it.

## Cross-cutting systems

Ten systems run across every era. Each is specified once here, and the era chapters refer back to them.

### X-1 World Tier mapping

Apotheosis 9 added World Tiers: raising the tier improves loot and strengthens every enemy, and from the Frontier tier Apothic Invaders can appear. The pack lets each player choose a tier up to a cap set by their Eyes.

| Milestone | Highest selectable World Tier |
| --- | --- |
| Start | 1 |
| 3 Tier I Eyes | 2 (Frontier: Invaders begin) |
| First Tier II Eye | 3 |
| First Tier III Eye | 4 |
| Dragon victory | 5 |

Lowering the tier is always allowed, so a builder can stay safe.

### X-2 Hazard meters

Each hazard has a 0–100 meter. Exposure fills it, and it drains by 5 per second outside the hazard (*proposal* numbers throughout).

- **Fill rate:** 1 per second in mild zones, 2 in strong zones, 4 in extreme zones.
- **At 50:** a warning and a mild debuff (Slowness I, or the hazard's own effect).
- **At 75:** a strong debuff.
- **At 100:** 1 heart of damage every 2 seconds.
- **Countermeasures:** gear cuts the fill rate by 50%, a powered gadget by 100%, a consumable by 100% for its duration. Reductions add up to a cap of 100%.

| Hazard | Where | Countermeasures (≥ 2 each) |
| --- | --- | --- |
| Heat | Nether deltas, Cinder zones, Primordial lava modules | Fire Resistance, Thermal Regulator, Cinder gear |
| Cold | Iceika, glaciers, Permafrost Forest | Iceika armour, Thermal Regulator, warm meals (Farmer's Delight) |
| Pressure | Abyss, deep ocean | Pressure Seal, Tropicraft scuba gear, Bathic suit |
| Darkness | Undergarden, Mortum, Gloom modules | Light sources, Night Vision, Umbral gear |
| Corruption | Undergarden infection, Voidscape | Rogdorium infusion (native), Cleanse Injector, Vacuum gear |
| Sound | Otherside, Silent modules | Sneaking, Echo Damper, `dampens_vibrations` armour |
| Temporal drift | Chrono Dawn | Horologe gear, Stillglass consumables, Return Kit |
| Void | Voidscape, End edges | Void Tether, Vacuum gear |

### X-3 Rift Incursions (opt-in)

Periodic rifts open near colonies and send realm mobs at them.

- **Opt-in:** off by default; the colony owner turns it on. Rift Wards exclude chosen areas.
- **Frequency:** at most once every 3 in-game days, and only while an owner or officer is online. There are no raids on offline players or unloaded chunks.
- **Strength:** one tier below the owner's highest Eye tier, never above.
- **Duration:** 5 minutes, ending with an elite captain.
- **Rewards:** materials of that tier which the players can already get. A rift never bypasses a gate.
- **Load:** the scheduler skips a rift while the server is overloaded.

### X-4 Codex and ledger

The Codex is the player-facing journal: discoveries, hazards, Eye progress and the bestiary. The ledger is the server's record behind it. The ledger is per player and read-only to computers through the Ledger Reader. Rarity colours always come with a text label.

### X-5 Team milestones

A team shares a milestone only with members who took part (in range and active in the last 60 seconds). Late joiners keep their own progress. Buying or copying an item never transfers a milestone.

### X-6 Discipline rules

One sigil slot, plus a hybrid slot from the first Tier III Eye. Swaps cost 10 minutes of cooldown. Upgrades come one per tier of Eyes. In PvP, sigil passives run at half strength (PvP ruleset).

### X-7 Travel rules

- Waystones link only to dimensions the player entered on foot.
- Interdimensional jumps need the player's own Eye for that realm and cost XP plus an ender pearl (*proposal*).
- Chrono Dawn keeps its native one-way entry until its portal is stabilised.

### X-8 Death in realms

Corpse keeps items in a body that does not despawn. A body that falls into the void is moved to the player's last safe position, and the Codex marks every body on the map.

### X-9 Loader budgets

Each player has a weighted chunk budget: 9 units at the start and 9 more per era (*proposal*). Costs per chunk: Redstone & Machines 1, Full simulation 3, Player-like ecology 5. Budgets count per player account, so making extra teams does not add budget.

### X-10 Mob elements

Realm mobs take their realm's element through a tag. Each mob family resists its own element by 50% and has one weakness, shown in Jade. Overworld mobs are mostly physical, with biome flavour (for example Chill arrows from cold-biome skeletons).

## Realm audit and Eye objectives

The audit was done from wikis and release pages instead of in game. Every realm now has named zones and bosses, and four realms are Conquest-only because their own progression requires the bosses. Each objective is measurable, so the quest system can check it automatically.

**Audit findings that change the design:**

- **Divine Twilight is Conquest-only.** In DivineRPG the twilight dimensions get darker and harder in sequence, and each boss drops the hearts that build the next portal (Sunstorm in Eden must die before the Wildwood). The Survey track would skip that native chain, so it is not offered.
- **Vethea's Raglok is excluded from objectives** until tested. The wiki warns that defeating Raglok corrupted saves in older versions (noted as fixed in newer ones). Wreck and Lady Luna cover the top layer.
- **Abyss slot: Abyssal Planet.** It is a 1.21.1 NeoForge mod with a vast underwater dimension and Kraken and Abyssal Serpent bosses. It is a young mod: pin a version and test early. Ocean's Descent, the old fallback, was removed in pass 4.
- **Iceika's boss** was added in DivineRPG 1.10.3; quests use its registry name from the pinned build.

### Tier I

| Realm | Zones | Bosses | Conquest | Survey |
| --- | --- | --- | --- | --- |
| Nether | Crimson and warped forests, soul sand valley, basalt deltas, wastes, Incendium and Luminous biomes | Wither; optional Cataclysm structures | Defeat the Wither | Visit 4 Nether biomes, enter a fortress and a bastion, brew 8 Fire Resistance potions |
| Aether | Highlands, skyroot forests, crystal islands, Bronze/Silver/Gold dungeons | Slider, Valkyrie Queen, Sun Spirit | Defeat the Sun Spirit | Clear the Bronze dungeon, tame a Moa, visit 4 island types, mine zanite and ambrosium |
| Tropics | Beaches, rainforest, mangroves, reefs and ocean, Koa towns, Ashen home trees | None (the Ashen tribe is neutral) | — (Survey only) | Visit 4 zones, trade with a Koa town, obtain an Ashen mask, build scuba gear and an air compressor, recover a reef relic |
| Undergarden | 16 biomes, including Depths, Infected Depths, Barren Abyss, Smog Spires, Forgotten Fields, Frostfields, Puff Mushroom Forest | Forgotten Guardian (Catacombs) | Defeat the Forgotten Guardian | Trade with the Stoneborn, ride a Dweller, visit 5 biomes including the Depths, infuse armour with Rogdorium |

### Tier II

| Realm | Zones | Bosses | Conquest | Survey |
| --- | --- | --- | --- | --- |
| Twilight Forest | Enchanted Forest, Swamp, Fire Swamp, Dark Forest, Snowy Forest, Glacier, Highlands, Final Plateau | Naga → Snow Queen (8); Castle Keeper (addon) | Snow Queen, then the castle vault | — (Conquest only: native locks) |
| Iceika | Frozen surface, ice forests, workshop villages, icy-brick dungeons | Iceika boss (DivineRPG 1.10.3+) | Defeat the Iceika boss | Have a Workshop Tinkerer upgrade a weapon with Snowflakes, loot an icy-brick dungeon, survive a surface night |
| Bumblezone | Floral Meadow, Pollinated Field, Hanging Gardens, hive caverns | Sempiternal Sanctum events (the white one is the Cosmic Crystal fight) | Complete 3 Sanctum events of different colours | Reach the Bee Queen's top trades, find a Sanctum with a Honey Compass, consume an Essence of the Bees |
| Chrono Dawn | Faded Plains, temporal ocean, swamp, desert | Chronos Warden, Clockwork Colossus, Temporal Phantom | Defeat all three | Stabilise the portal from Forgotten Library blueprints and claim Enhanced Clockstone in the Desert Clock Tower |

### Tier III

| Realm | Zones | Bosses | Conquest | Survey |
| --- | --- | --- | --- | --- |
| Otherside | Deeplands, Echoing Forest, Overcast Columns, Blooming Caverns; ancient temples | The Stalker (has a boss bar) | Defeat the Stalker | Visit all 4 biomes, loot an ancient temple, craft vibration-dampening armour |
| Arcana | Infinite Dungeon of Arcana: endless rooms, parkour traps, boss rooms, 5 NPCs | Dramix (5,000 HP, goes invisible), Parasecta (flying) | Defeat Dramix and Parasecta | Extract Arcanium, trade Lord Vatticus for a Wizard's Book, clear 10 trap rooms, build an Arcanium Reflector |
| Divine Twilight | Eden → Wildwood → Apalachia → Skythern → Mortum | Sunstorm, Termasect, Eternal Archer, Experienced Cori; Mortum: Densos, Reyvor, Karot, Vamacheron, Soul Fiend, Twilight Demon | Defeat each layer's boss and the Twilight Demon | — (Conquest only: hearts build the portals) |
| Abyss | Abyssal Planet's ocean biomes | Kraken, Abyssal Serpent | Defeat both | Visit 4 ocean biomes and recover treasure from the deepest pressure zone |

### Tier IV

| Realm | Zones | Bosses | Conquest | Survey |
| --- | --- | --- | --- | --- |
| Eternal Starlight | 20+ biomes, including Starlight, Permafrost and Scarlet forests and the Crystallized Desert | Gatekeeper (Overworld), Starlight Golem, Lunar Monstrosity, Permafrost | Defeat the three in-realm bosses | Finish the Starlight Story and survey 3 meteor-shower impacts |
| Voidscape | Void regions; native Paranoia (a heartbeat that quickens as it rises) | The Corrupted Pawn; augmented Null Servants (Titanite, Ichor, Astral) | Defeat the Corrupted Pawn and one augmented Servant | Purify Titanite, obtain an Astral Crystal, keep Paranoia below its peak for one in-game day |
| Vethea | Four dream layers | Hive Queen (layer 2), Quadro (layer 3), Dr. Karos, Wreck, Lady Luna (top layer) | Defeat Quadro and either Wreck or Lady Luna | Reach the top layer and forge a Vethean weapon from lumps |
| Astral | Setback and Astral: Lunar Spikes, Electric Swamps, Astral Arboretum, Crystal Pool | Void Giant | Defeat the Void Giant | Open the Astral Transmitter with Velka and visit both dimensions' main biomes |

**Return chapters** (after the Dragon) send each realm's players back for its three minerals: the vein in host rock, a budding-block outpost and the catalyst source (design doc).

## Realm content kits

Seven realms have no add-on mods: Chrono Dawn, Voidscape, Arcana, Vethea, Bumblezone, Undergarden and Astral. Each gets the same kit, built from mods already in the pack, so it has a guide, work to do, a threat and a reason to trade.

- **Guide:** an Easy NPC at the arrival point with the realm's lore chapter and its FTB Quests line.
- **Bounties:** a Bountiful board of 8–12 jobs from the realm's mobs and blocks.
- **Incursion:** a The Hordes pool made only of that realm's mobs.
- **Colony:** a Ward recipe and a Domum Ornamentum style from the realm's blocks.
- **Export:** one realm-only good that other colonies buy, through LootJS drops and the Trade Post.

| Realm | Guide | Bounty themes | Incursion pool | Colony style | Export |
| --- | --- | --- | --- | --- | --- |
| Chrono Dawn | The Horologist | Repair time-worn structures; recover lost artifacts | Time-displaced mobs, rising waves | Brass and stone clockwork | Temporal dust for timer and accelerator recipes |
| Voidscape | The Last Cartographer | Map rifts; clear corruption | Void-corrupted mobs at night | Dark stone with light wards | Void essence for Era VI–VII shielding |
| Arcana | The Spell Archivist | Gather elemental crystals; clear shrines | Elemental creatures by element | Arcane stone and crystal | Elemental crystals for spell foci |
| Vethea | The Dreamwarden | Collect dream fragments; arena trials | Nightmare mobs | Dream wood and pale stone | Dream fragments for the Dream Discipline gear |
| Bumblezone | The Beekeeper | Honey and comb quotas; protect hives | Angry bee swarms | Comb and honey blocks | Royal jelly for food and potion chains |
| Undergarden | The Lost Miner | Ore quotas; hunt cave beasts | Rotten and cave beasts | Deepturf and depthrock | Undergarden metals for Era IV alloys |
| Astral | The Starseer | Map star sites; banish spirits | Astral spirits | Pale stone and starlight glass | Star shards for Era VII optics |

Each kit is a data pack plus a KubeJS file, so it can be tested and shipped one realm at a time.

## Elements, resistances and weaknesses

Seven damage elements sit beside physical damage: Fire, Frost, Shock, Arcane, Void, Temporal and Sonic. Everything else is a *status*, not an element. Each realm family resists its own element by 50% and takes +25% from one weakness (*proposal*). Bosses also resist every other element by 25%, except their weakness.

### Realm families

| Realm | Family element | Weakness | Native hook |
| --- | --- | --- | --- |
| Nether | Fire | Frost | Vanilla fire immunity kept |
| Aether | Shock | Void | — |
| Tropics | Physical (Toxin status) | Fire | Ashen darts apply Toxin |
| Undergarden | Void (corruption) | Arcane | Utheric infection counts as Corruption |
| Twilight Forest | Arcane | Fire | — |
| Iceika | Frost | Fire | Hastreus' Slowness counts as Chill |
| Bumblezone | Physical (Toxin status) | Frost | Bee stings apply Toxin |
| Chrono Dawn | Temporal | Sonic | Native slowed mobs keep their slowness |
| Otherside | Sonic | Shock | Vibration detection unchanged |
| Arcana | Arcane | Void | — |
| Divine Twilight | Arcane (Eden to Skythern), Void (Mortum) | Void, then Arcane | — |
| Abyss | Physical (Soaked status) | Shock | Soaked + Shock triggers Conduct |
| Eternal Starlight | Shock (photonic) | Void | Crystal infection counts as Corruption |
| Voidscape | Void | Arcane | Maps onto Voidscape's own Voidic damage and defence stats |
| Vethea | Arcane | Sonic | — |
| Astral | Shock | Frost | Electric swamps apply Shock |

### Statuses (not elements)

| Status | Source | Interaction |
| --- | --- | --- |
| Chill (stacks) | Frost hits, Stray arrows, Iceika | 3 stacks = Frozen |
| Burning | Fire hits | With Frost: Thermal Shock |
| Soaked | Water, rain, Abyss | With Shock: Conduct |
| Toxin | Poison, Wither, stings, darts | Removed by Cleanse; blocked by Hex |
| Corruption | Utheric infection, void zones, crystal infection | Fills the Corruption hazard meter |
| Root | Nature attacks, vines | Cannot move for 1–2 s; can still attack |
| Drift | Temporal hits | Cooldowns 30% slower |
| Exposed | Posture broken | Takes full damage for 3 s |

The Primordial modules' extra "elements" map onto this system: Nature → physical + Root, Corruption → Void, Biological → physical + Toxin, Light → Arcane with +30% against undead and void, Water → Soaked, Photonic → Shock, Illusion → Arcane, Displacement → Void.

### Magic schools mapped to elements

| Source | School → element |
| --- | --- |
| Iron's Spells | Fire → Fire; Ice → Frost; Lightning → Shock; Holy → Arcane (radiant bonus); Ender → Void; Evocation → Arcane; Eldritch → Sonic; Nature → physical + Root; Blood → physical + Toxin (*verify* the school list in the pinned build) |
| Ars Elemental | Fire → Fire; Water → Soaked; Earth → physical + Root; Air → Shock |
| Gadgets and alloy cores | As listed in the combat design |

**Implementation:** elements are damage-type tags plus attributes for resistance. Where Apotheosis' attribute library already defines an elemental damage attribute, the pack uses it instead of adding a new one (*verify* names in Apothic Attributes).

## Ender Dragon and Primordial modules

Both fights follow the same rules: every big hit is telegraphed, posture breaks are the main damage window, and no attack is a guaranteed kill for a geared, alert player. All numbers are *proposals* for playtests.

### Shared fight rules

- **Telegraphs:** at least 15 ticks for normal attacks, 30 for heavy attacks and 60 for ultimates, each with a sound cue.
- **Damage ceiling:** no single hit deals more than 40% of a fully geared player's health, unless it has a 30-tick telegraph and a visible safe zone.
- **Exposed:** a posture break makes the boss take +50% damage for 4 seconds.
- **Group scaling:** +40% health per extra participant for the Ender Dragon and +50% for the Primordial, capped at ×4. Every participant gets their own loot.
- **No timed enrage** and no endless invulnerability phases.

### Ender Dragon rework

| Part | Value |
| --- | --- |
| Health | 1,200 (vanilla: 200) |
| Posture | 400; doubled posture damage while perched |
| Crystals | The vanilla 10. Each tower glows 20 ticks before its heal pulse, and caged crystals need the cage broken first |
| Breath | Head-lowering wind-up plus a sound cue; the acid cloud is unchanged |
| Knockback | Cannot throw a player past the island edge; Void Tether covers the rest |
| First-victory reward | Ledger entry, Draconic Evolution's Dragon Heart, the vanilla egg and end-city access |
| Repeat fights | Vanilla respawn ritual and vanilla rewards |

### Primordial Dragon base

| Part | Value |
| --- | --- |
| Health | 6,000 solo |
| Posture | 800 |
| Phases | 1 Awakening (100–80%), 2 Breath (80–60%), 3 Bulwark (60–40%), 4 Cataclysm (40–20%), 5 Convergence (20–0%) |
| Drops per participant | 1–3 of each of its four Aspects, Primordial Scales; the Core on a player's first victory |

### The 16 modules

| Tier / phase | Module | Attacks (telegraph) | Counterplay |
| --- | --- | --- | --- |
| I / Awakening | Infernal | Lava channels crack open along glowing lines (30 ticks); flame-trail dive; ember shower | Fire Resistance, Thermal Regulator; Frost hits on its heated scales deal double posture |
| I / Awakening | Celestial | Fight over cloud platforms; sky dive with a shadow marker (40 ticks); Shock thunderclap (30-tick charge) | Glide and Grav Anchor; Gravity Snare pulls it down for a posture window |
| I / Awakening | Verdant | Canopy arena; heals 1% per second in sunlight; vine lash applies Root | Break the three Sun Lenses to stop the healing; Fire burns the vines |
| I / Awakening | Gloom | Darkness; a glow pulse every 10 s shows its position; corruption pools spawn | Light sources, Night Vision, Umbral gear |
| II / Breath | Ancient | Breath summons shadow copies of Twilight Forest boss attacks (Hydra fire, Lich bolts, Naga charge), each with its original telegraph | Players who know the Twilight bosses read the patterns |
| II / Breath | Glacial | Frost cone adds a Chill stack every 0.5 s; ice pillars rise as cover | Fire, Thermal Regulator; hide behind pillars |
| II / Breath | Hive | Honey spit leaves Slowness pools; swarm clouds apply Toxin | Cleanse Injector, Repulsor Pulse |
| II / Breath | Chrono | Breath leaves time-slowed zones for 8 s; 3 s later it repeats the last breath on the same spot (marked) | Read the echo marker; Horologe gear |
| III / Bulwark | Silent | It goes blind and hunts by sound; sculk minions shriek to reveal players | Sneak, Echo Damper; hits from undetected players deal triple posture |
| III / Bulwark | Arcane | Rune shield breakable only by the element shown on the rune (changes every 15 s); rune circles are safe zones | Bring two or more elements |
| III / Bulwark | Radiant | Sweeping light beams; guardians in the shadows heal it | Kill the guardians in the shadows; stay out of the beams |
| III / Bulwark | Abyssal | The arena floods in waves every 30 s; deep-sea minions | Pressure Seal; Shock on the soaked Dragon triggers Conduct |
| IV / Cataclysm | Stellar | Rotating laser grid (60-tick warm-up); meteor fall on marked circles | Move with the grid gaps; leave the circles |
| IV / Cataclysm | Void | The arena breaks into islands; void pull towards the edges | Void Tether, Nexus core, Grav Anchor |
| IV / Cataclysm | Nightmare | Four illusory copies; only the real one casts a shadow | Watch the shadows; illusions vanish on one hit |
| IV / Cataclysm | Nexus | Swaps players' positions; teleport traps (marked squares) | Nexus core gives immunity; Grav Anchor |

**Phase 5 (Convergence)** runs all four modules at 50% strength. Reactions between modules create the unique moments: a Celestial thunderclap over an Abyssal flood chains Conduct; Infernal lava under Glacial breath throws steam that blocks sight. The final damage window comes from timed parries on its claw swipes.

**Testing:** an automated harness spawns all 256 combinations on a test server, runs a scripted bot through each phase, and flags any combination whose overlapping attacks break the damage ceiling or remove every safe zone.

## Discipline upgrade trees

Each Discipline has four upgrades, one unlocked by the first Eye of each tier (the Tier IV upgrade comes with the first Tier IV Eye). Upgrades are automatic, so a swap keeps the player's tier. Values are *proposals*; in PvP every passive runs at half strength.

| Discipline | Tier I | Tier II | Tier III | Tier IV |
| --- | --- | --- | --- | --- |
| Vanguard | **Shield Bash:** 60 posture damage, 8 s cooldown | **Share the Load:** allies within 6 blocks take 15% less damage; a third of it is redirected to you | **Bulwark:** 360° block for 3 s at half speed, 20 s cooldown | **Last Stand:** lethal damage instead leaves you with an 8-heart barrier, once per 5 min |
| Duelist | **Clean Dodge:** a dodge that avoids a hit refunds the roll | **Flow:** the Combo Resonance window grows from 4 s to 6 s | **Bleed Finisher:** the third combo hit bleeds 2 hearts over 4 s | **Riposte Chain:** each riposte critical resets the parry cooldown |
| Ranger | **Mark:** a sneak-aimed shot marks the target: +15% damage from all sources for 8 s | **Piercing Volley:** every fifth arrow pierces up to 3 targets | **Elemental Ammunition:** arrows carry the element of an equipped core or gadget | **Overwatch:** standing still for 2 s gives +30% ranged damage until you move |
| Skyknight | **Dash Refresh:** a hit in flight refreshes the dash | **Glide Brake:** hover in place for 1.5 s mid-glide | **Shockwave Landing:** dive impact radius grows from 3 to 5 blocks and Roots for 1 s | **Sky Hold:** a dive hit grants a 3 s hover |
| Arcanist | **Attunement:** elemental spells cost 10% less mana | **Dual School:** a second school casts without penalty | **Chain Reaction:** a reaction refreshes one status on the target | **Spell Echo:** 15% chance a spell recasts at 50% power |
| Artificer | **Heat Sink:** Heat vents at 7/s instead of 5/s | **Deploy Turret:** one FE turret (needs a belt cell) | **Escort Drone:** a personal drone that picks up loot and fires light shots | **Overclock:** gadgets generate no Heat for 6 s, 60 s cooldown |
| Summoner | **Extra Summon:** +1 summon slot | **Swap:** trade places with a summon, 10 s cooldown | **Command Mark:** summons focus a marked target and deal +20% to it | **Bound Companion:** one Bio-Spawner creature becomes a permanent companion (needs Era VII to use) |
| Stalker | **Silent Sprint:** sprinting makes no vibrations | **Smoke Step:** a dodge grants 2 s of invisibility | **Mark and Vanish:** vanish for 3 s; the next hit on the marked target deals 2.5× | **Shadow Double:** a decoy that draws aggro for 4 s, 45 s cooldown |

**Rules:**

- The hybrid slot (from the first Tier III Eye) gives the second sigil's passive and its Tier I and II upgrades only, so a hybrid never matches a full specialist.
- Sigils are not tradeable items once bound, and replicating a sigil gives an unbound copy with no upgrades (upgrades live in the ledger, not on the item).

## Practice and Mastery

Some abilities aren't bought or crafted: they unlock when a player has practised the activity behind them, and they grow stronger the more they are used. A player who sprints everywhere earns the Dash; a player who dashes a thousand times masters it.

### How it works

- **Two layers.** *Project MMO* keeps activity skills (Agility, Swimming, Flying, Combat, Archery, Magic, Summoning, Mining, Woodcutting, Farming, Taming, Smithing, Cooking, Alchemy, Engineering, Stealth). Doing the activity gives that skill experience. Reaching a skill level **unlocks** an ability. Each ability then keeps its own **mastery counter**: every use counts.
- **Ranks:** mastery ranks I–V at 25, 100, 400, 1,500 and 5,000 uses. Ranks never decay, so time away isn't punished.
- **Separate from Disciplines.** Disciplines are choices (point trees in Pufferfish's Skills); practice abilities are earned by everyone who does the activity. A Discipline can add a bonus to a matching ability (the Duelist gets a second Dash charge, for example).
- **Fair limits:** abilities never skip an Eye or an era gate, in PvP they run at half strength, and the Codex has a Practice page that shows every ability, its unlock and the player's progress. A toast announces each new rank.

### Abilities

| Ability | Unlocked by practising | Mastered by | Rank I → Rank V | Built with | Discipline bonus |
| --- | --- | --- | --- | --- | --- |
| Dash | Agility 15 (sprint about 5 km) | Dashes | 4-block dash, 6 s cooldown → 2 charges, 3 s cooldown, air dash, 0.25 s of invulnerability | Pack mod (keybind) | Duelist: +1 charge |
| Double Jump | Agility 25 (jumps and falls survived) | Double jumps | One extra jump → higher jump that resets a glide | Wall Jump TXF, gated by Project MMO | Skyknight: jump refunds the dash |
| Parkour | Agility 10 | Vaults and wall runs | Vault and cling → wall run, roll on landing, long wall run | ParCool, actions gated by level | Stalker: silent wall run |
| Combat Roll | Agility 10 + Combat 10 | Rolls that avoid a hit | Roll, 4 s cooldown → 2 s cooldown with a refund on a dodge | Combat Roll, gated | Duelist: refund chance doubled |
| Glide Control | Flying 10 (distance glided) | Glide time | Gliders → paraglider stamina +100%, updraft bonus | Gliders, Paragliders | Skyknight: glide brake earlier |
| Aerobatics | Flying 30 (elytra distance) | Elytra flight time | Roll control → smokestack launch, faster rocket boost, mid-air brake | Do a Barrel Roll, Aileron | Skyknight: dive stagger radius +1 |
| Deep Breath | Swimming 15 (time underwater) | Dives | +10 s air → +60 s air and fast swim | Project MMO perk | — |
| Power Strike | Combat 20 (melee kills with heavy weapons) | Charged hits | Charged hit, +30% posture damage → +80%, cleave | Pack mod on Better Combat | Vanguard: stagger on charged hit |
| Riposte | Combat 25 (successful parries) | Ripostes | Riposte window +2 ticks → +6 ticks and a guaranteed critical | Pack mod (posture system) | Duelist: chain ripostes |
| Quick Draw | Archery 15 (bow hits) | Fully drawn shots | Draw 10% faster → 35% faster | Project MMO perk | Ranger: first shot from stealth always critical |
| Volley | Archery 30 (hits over 30 blocks) | Volleys | 3-arrow volley → 5 arrows, homing on marked targets | Pack mod | Ranger: volley applies Mark |
| Spell Weaving | Magic 20 (spells cast) | Spells cast | Cast speed +5% → +20%, mana cost −15% | Project MMO with the Iron's Spells compat | Arcanist: weave two schools |
| Familiar Bond | Summoning 15 (summons' kills) | Summon time | Summons +10% health → +40% and one extra summon | Project MMO perk | Summoner: summons inherit Discipline resistances |
| Vein Mining | Mining 20 (ore mined) | Veins mined | 8 blocks → 64 blocks per use | FTB Ultimine, gated by level | — |
| Tree Felling | Woodcutting 15 (logs cut) | Trees felled | Small trees → any tree, leaves cleared | FallingTree, gated | — |
| Green Thumb | Farming 15 (crops harvested) | Harvests | Right-click replant → +1 yield chance, bonemeal radius | RightClickHarvest, Project MMO perk | — |
| Beast Bond | Taming 20 (animals tamed and bred) | Days ridden | Mounts +10% speed → +30% speed and health; dragons obey sooner | Project MMO perk | Summoner: pets share buffs |
| Rider | Taming 10 + Combat 10 | Mounted kills | Mounted attacks +10% → +30%; lance charge | Pack mod | Vanguard: charge knockback |
| Smith's Eye | Smithing 25 (items reforged or smithed) | Reforges | Reforge cost −10% → one reroll of a single affix | Apotheosis reforging, Project MMO | Artificer: extra gem socket chance |
| Chef's Touch | Cooking 15 (meals cooked) | Meals | Meal effects +10% duration → +50% and one extra saturation | Project MMO Farmer's Delight compat | — |
| Brewmaster | Alchemy 15 (potions brewed) | Potions | Potions last +10% → +50%; splash radius up | Project MMO perk | Arcanist: one extra potion slot |
| Pilot | Engineering 20 (airship flight time) | Flights | Airship fuel use −10% → −30%, steadier controls | Pack mod for Create Aeronautics | Artificer: drone escort range |
| Stealth Step | Stealth 15 (time crouched near hostiles unseen) | Undetected kills | Quieter crouch → no vibrations while crouched | Project MMO perk, Echo Damper rules | Stalker: backstab bonus +25% |
| Gadget Overdrive | Engineering 30 (gadget uses) | Gadget uses | Heat vents 5% faster → 20% faster, one overdrive per minute | Pack mod (Gadget Belt) | Artificer: overdrive costs no Heat |

**Implementation:**

- Project MMO handles the skills, experience sources and the unlock thresholds.
- KubeJS gates other mods' features (Ultimine, FallingTree, ParCool actions, Wall Jump) until the level is reached (*verify* each mod's hook).
- The pack mod adds the active abilities that no mod offers (Dash, Power Strike, Riposte, Volley, Rider, Pilot, Gadget Overdrive) and the mastery counters.

## RPG class kits and Disciplines

The RPG Series class mods add gear sets and spells. Here they act as kits for the eight Disciplines, so classes don't compete with them. The Discipline gives the passive and upgrade tree; the kit gives weapons, armour and skills.

| Discipline | RPG class kits | Other support |
| --- | --- | --- |
| Vanguard | Paladins & Priests (paladin), Berserker | Paladin Spells, Epic Knights armour |
| Duelist | Rogues & Warriors (warrior), Forcemaster, Berserker | Better Combat, Malfu Combat Animation, Combat Roll |
| Ranger | Archers, Archers Expansion | Simply Bows, More Bows and Arrows, Better Crossbows |
| Skyknight | — | Do a Barrel Roll, Aileron, Dragon Mounts, Wings of Fire |
| Arcanist | Wizards, Elemental Wizards | Iron's Spells, Ars Nouveau, Mahou Tsukai |
| Artificer | — | Gadget Belt (pack), Iron's Jewelry, MekaSuit, PneumaticCraft armour, Iron Jetpacks |
| Summoner | Druids | Goety, Eidolon, Iron's familiars |
| Stalker | Rogues & Warriors (rogue), Witcher | Wooled Boots, Echo Damper, Sound Visualizer counters |
| Support (no Discipline) | Bard, Paladins & Priests (priest) | Party buffs for group play |

**Combat feel:**

- **Animation:** Malfu Combat Animation, Better Combat Particle and Strike After Swing (mob hits land when the swing ends, which follows the telegraph rule).
- **Readability:** Damage Numbers.
- **Boss music and tracking:** Exileds Boss Music and Boss Checklist.
- **Epic Fight:** removed in pass 4. Better Combat is the only combat system, so posture and parry are tested once.

## Combat and spell systems

**One combat system.** Better Combat runs all melee: swings and combos (with Better Combat Particle), Combat Roll and ParCool's dodge for Dash, Shield Parry for parry and posture. Epic Fight and its compat mods were removed in pass 4. Running both would split every weapon, animation and Discipline into two versions, and the RPG Series class weapons are built for Better Combat.

**Spell systems.** Each system has its own job, so players don't stack three spell bonuses on one build.

- **Iron's Spells:** the main spell system: schools, mana, spellbooks and realm spells.
- **Spell Engine (RPG Series):** class kits tied to weapons; its spells come from the weapon, not a book.
- **Ars Nouveau:** spells crafted from glyphs, mostly for utility and automation.

Spell power bonuses from one system count only toward that system's spells. A KubeJS check caps total spell power from all gear at +150% over base, so no mix of sets breaks the boss balance.

## Magic by era

With 43 magic mods there are eight separate magic systems. Each has its own place, so none of them replaces another.

| Era | Magic | Element focus | Role |
| --- | --- | --- | --- |
| I–II | Hexalia, Hexerei, Iron's Spells (common spells), Ars Nouveau (tier 1) | Arcane, Frost, Fire | First spells, herb witchcraft, brooms |
| III | Nature's Aura, Botania (Revived), Occultism, Forbidden & Arcanus | Physical (nature), Arcane | Magic that rewards gardens and rituals; Botania mana networks |
| IV | Malum, Theurgy, Neo Vitae, Mahou Tsukai, RPG Series classes | Void, Arcane, Fire | Spirit and blood magic, alchemy that matches the chemistry catalogue, class gear |
| V | Goety, Eidolon, Biomancy, Iron's rare spells, Ars glyph tier 3 | Void, Toxin | Necromancy armies for the Summoner, flesh-magic biotech beside the Bio-Spawner |
| VI | Extra Botany, Masterful Botany, Iron's epic spells, realm spellbooks (Twilight, Otherside, Eternal Starlight, Cataclysm) | Every element | Endgame magic gear and boss-dropped schools |
| VII–VIII | Iron's legendary spells, Primordial alloy cores | Every element | Spell power that ties into the Primordial gear |

Every school, glyph family and spell maps to one of the seven elements (see the elements map). Rare and stronger spells are still gated by Eye tier.

## Gadgets, belt cells and alloy recipes

**Order fix:** gadgets arrive in Era III, before the realm crystals in Era V. So every gadget has two marks:

- **Mk I** is built from native realm materials, steel and a basic circuit.
- **Mk II** is an upgrade at a smithing table: the Mk I gadget plus 4 shards of its crystal plus 1 ingot of its alloy. Mk II doubles the gadget's strength or halves its cooldown (one or the other, chosen per gadget) and allows a matching alloy core.

### Belt cells

| Cell | Capacity | Recipe | Era |
| --- | --- | --- | --- |
| Basic | 1M FE | Mekanism Basic Energy Cube parts: 4 steel, 2 redstone blocks, 1 basic control circuit, leather strap | III |
| Advanced | 10M FE | 4 Basic cells + 2 advanced control circuits + 1 Osmium block | IV |
| Elite | 100M FE | 4 Advanced cells + 2 elite control circuits + 1 Fused Alloy ingot (any) | VI |

Belt cells charge in any FE charger. Gadgets draw from the cell, not from the item. The belt holds one cell and up to four gadgets.

### Gadget recipes (Mk I)

| Gadget | Native input (realm) | Shared input | Cost per use |
| --- | --- | --- | --- |
| Aegis Projector | Aether ambrosium + zanite | Steel plates, basic circuit | 20k FE per absorbed heart |
| Cleanse Injector | Tropics pineapple + Bumblezone royal jelly | Glass vial, basic circuit | 50k FE |
| Repulsor Pulse | Iceika frost core (Hastreus drop) | Steel, copper coil | 30k FE |
| Grav Anchor | Twilight Forest fiery ingot | Steel, basic circuit | 10k FE per second |
| Void Tether | Undergarden cloggrum + utherium | Ender pearl, steel cable | 40k FE |
| Echo Damper | Otherside sculk material (Deeper and Darker) | Wool, basic circuit | Passive, 1k FE/s |
| Thermal Regulator | Nether magma cream + Iceika ice | Copper, basic circuit | Passive, 2k FE/s |
| Pressure Seal | Abyss deep-sea material | Rubber (IE or Mekanism), glass | Passive, 2k FE/s |
| Gravity Snare | Twilight Forest carminite | Iron chain, basic circuit | 60k FE |
| Blink Coil | Arcana material + ender pearl | Gold coil, advanced circuit | 80k FE |

The Mk I circuit is a Mekanism basic control circuit or an IE circuit board (tags `c:circuits/basic`), so either tech lane can build gadgets.

### Alloy recipe routes

Each realm alloy has four routes: the base metal (the realm's structural ore) + catalyst (the realm's catalytic material) + one shared metal. All routes give the same output; only throughput differs.

| Route | Machine | Recipe shape | Notes |
| --- | --- | --- | --- |
| Arc | Immersive Engineering Arc Furnace | 2 base ingots + 1 catalyst + 1 shared metal → 2 alloy ingots, plus slag | Highest yield with electrodes; slag goes to Era V fertilizer |
| Infuse | Mekanism Metallurgic Infuser | 1 base ingot + 20 mB catalyst infusion → 1 alloy ingot | Each catalyst becomes an infusion type (`pack:infuse_<realm>`), 10 mB per catalyst item |
| Blast | Immersive Engineering Arc Furnace | 2 base dusts + 1 catalyst + 1 shared metal → 2 alloy ingots, 512 FE/t set in the recipe, graphite electrodes | Highest throughput |
| Mix | Create heated mixing | 3 base nuggets + 1 catalyst dust → 3 alloy nuggets, superheated | Slow; available without power to a Create-first player |

**Fused Alloys** (Era VI) need a single route: Draconic Evolution fusion with Terminite ingot in the core and 1 realm alloy, 1 chaos shard fragment and 2 Concordium dust on the injectors at Wyvern tier → 2 Fused ingots. Cost: about 64M FE per craft (*proposal*).

**Compressed blocks** use the shaped 3×3 crafting for x1–x3 and an Applied Energistics 2 or Extended Crafting pattern for x4 and above, so automation is expected past x3.

## Replicator price classes and anchors

The Replicator copies the real item in its template slot and costs only energy. Every price must be at least 3× the marginal energy of making the item in a factory, so replication is a convenience, never the cheapest supply. Prices are 64-bit FE; machines charge through any number of `int`-sized FE transfers per tick.

### Classes

| Class | What it covers | Pricing rule | State handling |
| --- | --- | --- | --- |
| A — raw renewable | Dirt, logs, crops, cobble, mob drops | Anchor × value-graph depth | Copy |
| B — processed | Ingots, plates, alloys of vanilla and mod metals | Sum of inputs × 1.5, then the 3× floor | Copy |
| C — components | Circuits, cells, machine parts | Recipe-graph sum × 2 | Copy; stored energy and fluids are emptied |
| D — rare and realm | Realm minerals, alloys, Fused Alloys, Nether Star, boss trophies | Highest anchor per input, × 3 | Copy; ownership tags removed |
| E — stateful gear | Enchanted, socketed, levelled or bound items | Base + 1e14 per enchantment level + socket values | Adapter (copies item, strips enchantments and gems) or rebind (unbound copy) |
| F — authority | Concordium, Primordial crystals, Aspects, Hearts, the Core, Eyes, sigils with upgrades, ledger and colony items | — | Refused |

### Anchor prices and time

| Item | Price (FE) | At 2e8 FE/t (Era VI line) | At 1e10 FE/t (Era VIII line) |
| --- | --- | --- | --- |
| Dirt | 1e12 | 4 min 10 s | 5 s |
| Iron ingot | 5e12 | 20 min 50 s | 25 s |
| Ender pearl, blaze rod | 8e12 | 33 min 20 s | 40 s |
| Steel ingot | 8e12 | 33 min 20 s | 40 s |
| Diamond | 2e13 | 1 h 23 min | 1 min 40 s |
| Elite control circuit | 1e14 | 6 h 57 min | 8 min 20 s |
| Netherite ingot | 2e14 | 13 h 53 min | 16 min 40 s |
| 256k storage cell | 5e14 | 34 h 43 min | 41 min 40 s |
| Antimatter pellet | 1e15 | 2 d 21 h | 1 h 23 min |
| Realm alloy ingot | 2e15 | 5 d 19 h | 2 h 47 min |
| Fused Alloy ingot, Nether Star | 5e15 | 14 d 11 h | 6 h 57 min |
| Legendary gear (base) | 1e16 | 28.9 d | 13 h 53 min |

Compressed blocks are priced exactly: an x9 iron block holds 3,486,784,401 ingots, so it costs about 1.74e22 FE. That is unreachable on purpose, and the price display shows it in scientific notation.

### Exploit checks

- **Recoverable floor:** a copy never costs less than the FE you could recover by breaking it down (scrapping, recycling, burning) × 3.
- **Cycle check:** at pack build, a linear-programming pass over every recipe looks for loops that turn replicated items into more energy than they cost. Any hit fails the build.
- **No templates from creative or commands:** items with creative-only components are refused.
- **Perfect generations:** Bio-Spawner outputs are class F; the Replicator cannot launder the artificial tag.

## Concepts tuned to the pack

Each concept now names the mod it runs on, its unit and its numbers.

**Replicator** (Custom Machinery). The price rule stays: a copy costs at least 3× the energy of making the item in a factory. Three tiers set how fast it can spend that price.

| Tier | Era | Max draw | Built in |
| --- | --- | --- | --- |
| Mk I | VI | 50 MFE/t | Extended Crafting 7×7 table |
| Mk II | VII | 500 MFE/t | 9×9 table, Ender IO: Evolution parts |
| Mk III | VIII | 2 GFE/t | 9×9 table; one int-sized transfer per tick from a Bus–FE Bridge |

It never copies dragon crystals, Primordial drops, Perfect generations, singularities or items that hold stored data.

**Bio-Spawner and the Perfect roll** (Custom Machinery with Hostile Neural Networks). Each run lasts 300 t and draws 50× the data model's own simulation cost per tick. The rolls follow the pack design: hardware decides whether anything appears, fidelity decides how faithful it is, and only a faithful creature rolls for Perfect.

| Model tier | Perfect chance, given a faithful creature |
| --- | --- |
| Faulty | 0 |
| Basic | 1 in 400 |
| Advanced | 1 in 250 |
| Superior | 1 in 150 |
| Self Aware | 1 in 100 |

A Perfect creature has no synthetic flag. When it dies in the chamber, the Neural Imprinter writes a Perfect Sample worth 10 kills of training data to the model.

**Primordial crystal and the summoning** (Draconic Evolution). Each crystal still costs about 1 GFE in Fusion Crafting. The summoning draws 1 TFE from a Draconic energy core within 60 s, about 833 MFE/t. Only an energy core holds that much before Era VIII, so the summoning needs a charged core or an Era VII tokamak running beside it.

**Tokamak black start** (Custom Machinery). A tokamak needs stored energy to ignite. Start-up draw = fusion power ÷ Q ÷ 0.4 wall-plug efficiency, converted to FE, held for 60 s.

| Tokamak | Fusion power | Start-up draw | Energy to store |
| --- | --- | --- | --- |
| 40 blocks, first-build magnets, Q 15 | 3.7 GW | 77 MFE/t | 92 GFE |
| 120 blocks, advanced magnets, ignited (started as Q 50) | 159 GW | 990 MFE/t | 1.2 TFE |

**Compressed blocks** (KubeJS with Extended Crafting). x1–x3 compress in a crafting grid for free. From x4 up they need the Extended Crafting Compressor at 100 FE per base item inside, so an x9 iron block costs about 350 GFE to press.

**Chemistry yields** (Mekanism and KubeJS). FE per mol = ΔH in kJ/mol × 2,500, divided by the efficiency for a cost and multiplied by it for a yield. Burning 1 bucket of hydrogen (285.8 kJ/mol) in a 40% generator gives about 286 kFE. The pack sets Mekanism's hydrogen fuel value to match, or adds its own generator if that value can't be set.

**Hazards in pack units.**

- Temperature (Cold Sweat, °C): Chrono Dawn 18, Voidscape −25, Arcana 20 with ±15 elemental zones, Vethea 10 (−5 at night), Bumblezone 28, Undergarden 12, Astral −40 in the open sky and 5 near star sites.
- Radiation (Mekanism, Sv/h): 1 Sv/h at a running tokamak's first wall and 10 Sv/h at the collider's beam dump. Every metre of the pack's shielding blocks cuts the rate tenfold. The machine's script adds the source through Mekanism's radiation command, so Mekanism's own dose, damage and Hazmat Suit rules apply.

## Per-mod integration sheets

Each sheet says where the mod sits in the eras, what it is for in this pack (its *role*), what the pack changes, and the guard that keeps it from replacing another mod's role.

### Create

- **Eras:** I–VIII; the default first tech.
- **Role:** visible logistics and the no-electricity route.
- **Changes:** basic circuits get a Create sequenced-assembly recipe (copper sheet → deploy redstone → deploy gold nugget → press), so Create-first players reach Era III without another tech mod. Create 6 packages, frogports and stock tickers carry colony supply contracts; trains carry them to outposts in other realms through linked portals.
- **Stress budget:** a colony's Create district has a soft cap of 256 SU per citizen working there; beyond that, the colony gets a noise complaint (−5% happiness).
- **Guard:** heated mixing is the slowest alloy route; Create is never the throughput answer past Era V.

### Immersive Engineering

- **Eras:** II–V.
- **Role:** first electricity, heavy multiblocks, the Arc Furnace alloy route.
- **Changes:** Coke Oven and Blast Furnace in Era II; Arc Furnace in Era IV. Wires stay the long-distance power option; Mekanism cables are the in-base option.
- **Guard:** IE wires lose energy over distance; that is kept as a design reason to build substations.

### Mekanism

- **Eras:** III–VIII.
- **Role:** ore multiplication, chemistry, fission and fusion, antimatter.
- **Machine tiers per era:** basic III, advanced IV, elite V, ultimate VI.
- **Reactors:** fission in Era V with the radiation hazard meter; fusion in Era VI.
- **SPS:** the only antimatter source; at most 2 mB/t, 1,000 mB per pellet. Concordium needs one pellet, so the SPS is the Era VI bottleneck on purpose.
- **Guard:** the 5× ore line is capped by the pack's ore yield ladder (integration rule 4).

### Modern Industrialization and GregTech Modern, on FE

Both stay in the pack, converted to the pack's one energy unit.

- **Same unit:** each mod's EU is set to 1 EU = 1 FE, both ways (Modern Industrialization's forgeEnergyPerEu, GregTech's eu-to-fe and fe-to-eu ratios). At 1:1 EU is just FE under another name, and the language pack relabels it FE.
- **Connections:** Modern industrialization FE compat lets FE cables and generators plug straight into MI networks. GregTech's energy converters join its cables to FE networks.
- **Voltage stays a rule, not a unit:** GregTech's tiers become FE/t limits per amp (LV 32 FE/t, MV 128 FE/t and so on). Feeding a machine above its tier still damages it.
- **One metal set:** both mods' metals share the c: tags with everything else. Their ores and veins are switched off wherever another mod already adds the same metal, so each metal has one ore.
- **Scripts:** GregLink lets KubeJS 2101.7 edit GregTech's recipes, materials and veins.
- **Risk:** GregTech's 1.21.1 build is a beta last updated in July 2025. It is tested first, and it is the first mod to drop if it fails.

### PneumaticCraft: Repressurized

- **Eras:** III–VI.
- **Pressure tiers:** 5 bar in Era III, 10 bar in Era IV, 20 bar (advanced compressed iron) in Era V.
- **Role:** drones run realm outposts. A drone program can work in another dimension (the drone dimension condition), so outposts don't need chunk loaders as long as a player is in that realm.
- **Pneumatic Armour:** its sculk-sensor hack is the Otherside alternative to the Echo Damper.

### Applied Energistics 2 and addons

- **Eras:** IV–VIII.
- **Channels:** vanilla 8/32 channels kept. Addons: Mega Cells (Era VI), AE2 Things, ExtendedAE.
- **Autocrafting:** pack items autocraft except class F (authority) items. The Replicator can't take an ME pattern.
- **Create link:** Create stock tickers read the same item list through a bridge block (*proposal*; needs a small pack mod if no bridge mod exists).

### Industrial Foregoing

- **Role:** mob farms for drops. Three separate roles:
  - Industrial Foregoing **farms** produce drops from real spawned mobs.
  - The **Bio-Spawner** makes creatures with the artificial tag (no Eye credit, half drops).
  - **HNN** simulates the kill: drops, no entity, no lag.
- **Guard:** the Mob Duplicator is disabled; its role is the Bio-Spawner's.

### Powah and Draconic Evolution

- **Generator ladder:** Powah reactors (Era IV–V) → Mekanism fission (V) → Mekanism fusion and the first Stellar Tokamak (VI) → DE reactor (VII) → large Stellar Tokamaks (VII–VIII).
- **Changes:** Powah's top tier needs a realm alloy; DE's reactor needs Fused Alloy plating.
- **Energy core:** DE energy cores are the only storage above 1e12 FE until Era VIII.

### Iron's Spells 'n Spellbooks

- **Role:** caster class, the Arcanist's main kit.
- **Elements:** as in the elements map.
- **Addons:** only addons that are on 1.21.1 and actively updated (*verify* at lockfile).
- **Rarity gating:** common and uncommon spells from Era II; rare from Tier I Eyes; epic from Tier II Eyes; legendary from Tier III Eyes.

### Ars Nouveau

- **Glyph tiers:** tier 1 from Era II; tier 2 needs any Tier I realm mineral; tier 3 needs a Tier II realm alloy.
- **Source:** Source Condenser output kept; the Volcanic sourcelink is Nether-only.
- **Guard:** Ars automation (familiars and relays) counts as automation for the scheduler.

### Occultism

- **Role:** spirit workers as an alternative to colony citizens for players who don't want a colony.
- **Rule:** spirit workers can fill contract-board orders but never MineColonies building levels. Their upkeep is a contract that runs out.

### Apotheosis (Apothic modules)

- **World Tiers:** the 9 tiers are capped by the player's Eye tier: Eye tier I allows World Tiers 1–3, tier II 4–5, tier III 6–7, tier IV 8–9.
- **Affixes and gems:** each realm adds one gem family with a native element.
- **Alloy cores:** a core counts as an affix slot, so a core and an elemental affix of the same element don't stack.

### Silent Gear

- **Materials:** the 48 realm minerals each get a material entry. Structural ores are main parts; functional crystals are tips and gems; catalysts are coatings.
- **Traits:** each mineral gets one trait that matches its realm (e.g. Iceika ores give Chilling).
- **Guard:** Silent Gear tools cannot exceed the matching alloy gear's stats.

### Cataclysm, Bosses of Mass Destruction and Bosses'Rise

- **Placement:** BOMD bosses in Era III; Cataclysm's overworld bosses in Era IV; Cataclysm's Nether and End bosses in Era V; Bosses'Rise as side bosses.
- **Loot hooks:** each boss drops one Discipline-related trophy and a Survey item.
- **Known behaviour:** Cataclysm bosses cap per-hit damage and some disable flight; the Skyknight kit is tuned for that.

### Productive Bees and Mystical Agriculture

- **Discovery locks:** a bee or a seed for a material only appears after the player has picked up that material by hand.
- **No seeds or bees** for realm minerals, alloys or anything in class F.
- **Supremium:** needs a Tier II Eye. **Insanium** (Mystical Agradditions): Tier III Eye.

## Civilisation

### Colony food tiers and seasonal demand

| Food tier | Examples | Unlocks | Happiness |
| --- | --- | --- | --- |
| 1 Staples | Bread, baked potato, MineColonies basic meals | Building level 1–2 | +0 |
| 2 Prepared | Farmer's Delight meals, stews | Level 3 | +0.5 |
| 3 Regional | Dishes using one realm ingredient | Level 4 | +1 |
| 4 Feast | Feast blocks using two or more realm ingredients | Level 5 and the Colony Seal | +1.5 |

With Serene Seasons, crops out of season grow at 25% speed, and colony demand rises 20% in winter for warm meals. A colony that stores enough food before winter gets a "Well Provisioned" bonus (+0.5 happiness for the season).

### Tavern hiring and citizen skills

- Visitors at the tavern have one *specialty* skill at +5 over normal, rolled from the colony's realm theme.
- A visitor from a realm the player has Surveyed can arrive with a realm specialty (e.g. a Koa fisher, a Stoneborn miner). Their hiring cost is one realm-native item.
- A colony can have at most one specialist per building type.

### Contract Board pricing and anti-loop guards

- Contracts pay in colony coins and reputation, never in items the colony itself produced in the last 7 in-game days.
- **Price:** value-graph value × 1.2 at reputation 0, falling to × 1.0 at max reputation.
- **Guards:** a player can't fulfil their own posted contract; contracts can't be filled with replicated items (class D and above) or Bio-Spawner output; each item has a daily limit per colony.

### Colony research additions

| Research | Prerequisite | Effect |
| --- | --- | --- |
| Realm Cartography | University level 3 + any Tier I Eye | Citizens can staff outposts in Surveyed realms |
| Planar Logistics | Realm Cartography + Create trains or AE2 | Supply contracts work across dimensions |
| Alloy Metallurgy | University level 4 + any realm alloy | Blacksmith makes Mk I gadgets |
| Convergence Theory | All of the above + Tier III Eye + University level 5 | Colony Seal recipe unlocked |

### Colony styles by realm theme

Each realm theme gives a colony style pack using that realm's blocks (Aether skyroot, Undergarden grongle, Iceika frozen wood, and so on). Styles change only the look; they never change building stats. Only styles with a maintained 1.21.1 build are included (*verify* at lockfile).

### Colony guards for chunk anchors

- A colony anchor is a Player-like Ecology anchor (see X-9 Loader budgets) that costs no player budget while the colony has at least 10 citizens and a Town Hall level 3.
- Guards defend raids in loaded colony chunks even when nobody is online; raids are capped at one per in-game day while the owner is offline.

### Rift Incursion mob pools

| Incursion tier | Mob pool | Reward |
| --- | --- | --- |
| I | Mobs from the player's Tier I realms | Realm minerals (structural) |
| II | Tier II realms + Apothic elites | Crystals and catalysts |
| III | Tier III realms + mini-bosses | Alloys, gems |
| IV | Tier IV realms + a boss echo | Aspect shards (never full Aspects) |

Incursions are opt-in per colony and only use realms the owner has unlocked.

### Megacity milestones

| Milestone | Requirement | Reward |
| --- | --- | --- |
| Town | 25 citizens | +1 anchor slot |
| City | 75 citizens, 3 Regional foods | Colony trains and a second Contract Board |
| Metropolis | 150 citizens, all buildings level 5 | Colony Seal production at double speed |
| Megacity | 300 citizens, 4 realm outposts | A Megacity banner, a cosmetic title and a Steward Codex chapter |

## Colonies in every realm

MineColonies is a core mod: colonies can be founded in every dimension of the pack, each adapted to its realm.

### What MineColonies already allows

| Fact (from the MineColonies wiki and issue tracker) | Consequence for the pack |
| --- | --- |
| `allowotherdimcolonies` exists and defaults to true | Colonies in other dimensions need no core change |
| No option caps colonies per player; `allowinfinitecolonies` only lets a player abandon a colony to found another, and the wiki calls it buggy | Several colonies per player needs a small pack mod (charters, below) |
| Claim radius 4 chunks at start, 20 maximum; 8 chunks between colonies; 250 citizens per colony by default (range 100–500) | Realm colonies use the same claim rules; the pack adds its own citizen caps per colony |
| Raids have one global on/off switch, frequency and difficulty settings, and a `skyraiders` option; no per-dimension setting | Per-realm raid pools need pack code |
| Citizens stop working at night and in rain; a contributor says night is worked out from the world's internal time | Dimensions with a fixed sky need a clock test (see the table) |
| Known 1.20.1 bug reports for colonies in the Nether (save and reclaim problems) | Every realm gets a save-and-reload test before release |

### The Federation model

- **Capital:** each player's first colony, in any dimension (Overworld recommended). It uses MineColonies' normal rules and is the only colony that can reach 250 citizens.
- **Realm colonies:** one per dimension per player, founded with a **Realm Charter**. Each is a full MineColonies colony (own Town Hall, buildings, research, guards) and is listed under its capital as a member of the owner's Federation.
- **Eligible dimensions:** every dimension in the pack, including the Overworld, Nether, End and all 16 realms. Each of Divine Twilight's five layers (Eden, Wildwood, Apalachia, Skythern, Mortum) counts as its own dimension. Excluded: boss arenas, the Primordial arena around the End exit portal, and the main End island.
- **Teams:** on a server, allied players' colonies can join one Federation; each player still holds one charter per dimension.

### Realm Charters

- **Unlock:** the "Realm Cartography" colony research (University level 3 + any Tier I Eye), done in the capital.
- **Recipe:** a Town Hall hut + 8 native blocks of that dimension + 1 "Lodestone of \[realm\]" crafted only inside that dimension. A charter can only be placed in its own dimension.
- **Research sharing:** research already finished in the capital costs 50% in a realm colony and takes half the time. Realm-only research (each realm's specialty) is never discounted.
- **Emigration:** a pack tavern option moves a citizen between Federation colonies, keeping skills and resetting happiness to neutral. Limit: 2 moves per colony per in-game week.
- **Citizen caps:** realm colonies cap at 60 citizens, rising to 100 after the Megacity milestone. The capital keeps 250. A Federation's total cap is 600 citizens per player.

### Colony adaptation by dimension

Every realm colony gets four things: a **Ward** (a pack hut that protects citizens from the realm's hazard inside the borders, with a radius that grows with its level), a **raid pool** of native mobs, one **specialty building** with its own job, and one **realm export**: a good only that colony can make. Exports are ingredients for pack recipes (gadget Mk II parts, Concordium, colony foods), and nothing needs more than four of them.

| Dimension | Clock and terrain | Citizen hazard → Ward | Raid pool | Specialty building (job) → export | Style |
| --- | --- | --- | --- | --- | --- |
| Overworld | Normal day cycle | None | MineColonies' own raiders by biome | — (the capital's home) | Any |
| Nether | Fixed sky: clock test | Heat and fire → Ember Ward (fire immunity, lava-safe paths) | Piglin brutes, hoglins, wither skeletons | Foundry (Smelter-Master) → Netherforged Brick | Native Nether style |
| End (outer islands) | Fixed sky: clock test | Void falls → Rift Ward (rescues citizens who fall) | Endermen, shulkers, phantoms; `skyraiders` | Departure Point (Voyager addon) → Chorus Lattice | Purpur |
| Aether | Day cycle, sky islands | Falls → Cloud Ward (slow-fall in borders) | Aerwhale-mounted raiders, Zephyrs; `skyraiders` | Skyroot Mill (Aerwright) → Ambrosium Lamp Oil | Skyroot and holystone |
| Tropics | Day cycle, islands | Heat and sea → Reef Ward | Ashen war bands (Koa towns are allies; trade with them) | Koa Trading Post (Islander) → Tropical Spice | Bamboo and thatch |
| Undergarden | No sky: clock test | Darkness, Utheric corruption → Glow Ward | Rotlings, Dwellers, Stoneborn bandits (Stoneborn traders stay neutral) | Grongle Mill (Fungiculturist) → Gloomgourd Preserve | Grongle and depthrock |
| Twilight Forest | Fixed twilight sky: clock test | Locked-biome curses → charter only in biomes the owner has unlocked | Redcaps, kobolds, Twilight wraiths | Maze Archive (Cartographer) → Twilight Ink | Canopy and mazestone |
| Iceika | Constant snow (*verify*) → citizens may never work | Cold, Chill stacks → Hearth Ward (removes cold and the snow work-stop in borders) | Rollum, Frost Archers, Hastreus | Toy Workshop (Toymaker; Workshop Merchant style) → Snowflake Charm | Frozen wood and coalstone |
| Bumblezone | Enclosed hive | Bee wrath → Honey Ward (citizens' honey harvesting never triggers wrath) | Angered bee swarms, honey slimes | Apiary Hall (Hivekeeper) → Royal Jelly Wax | Honeycomb |
| Chrono Dawn | Temporal effects | Drift status → Clock Ward (citizens immune to Drift) | Time-displaced mobs | Horologe (Clockmaker) → Stilled Gear | Brass and clockwork |
| Otherside | No sky; wardens | Vibrations call wardens → Hush Ward (shriekers in borders are inert; buildings must use `dampens_vibrations` blocks to count) | Sculk-born mobs; never wardens inside borders | Echo Chamber (Listener) → Echo Resin | Wool-lined deepslate |
| Arcana | Dungeon maze | Dungeon spawners → Rune Ward (spawners in borders go dormant) | Arcana dungeon mobs | Arcanium Scriptorium (Scribe) → Collector Fragment | Dungeon brick |
| Divine Twilight (each of 5 layers) | Fixed sky per layer: clock test | Layer mobs → Twilight Ward | Mobs of that layer | One per layer: Eden Gardens, Wildwood Lodge, Apalachia Kiln, Skythern Loom, Mortum Crypt → one Twilight Essence each | Layer blocks |
| Abyss | Ocean planet | Drowning, pressure → Dome Ward (an air dome; buildings only inside it) | Deep-sea mobs; Kraken never in raids | Kelp Works (Diver) → Pressure Pearl | Domes and sea glass |
| Eternal Starlight | Starlit sky | Crystal infection → Prism Ward | Crystal-infected mobs | Star Lens Hall (Astronomer) → Starlight Shard | Crystal and starlight wood |
| Voidscape | Void with islands | Voidic damage, Paranoia → Voidic Ward (needs Voidic defence gear on guards) | Null Servants (unaugmented only) | Silence Monastery (Voidkeeper) → Null Thread | Void-stone |
| Vethea | Dream inventory | Items cannot be carried in or out → the colony is built only from Vethea materials | Vethea mobs of the colony's layer | Dream Workshop (Dreamweaver) → no item export: pays in Federation reputation and Capital happiness | Dream blocks |
| Astral | Electric swamps | Shock → Grounding Ward | Native shock mobs | Capacitor Yard (Lineworker) → Charged Coil | Native stone |

**Vethea charter:** DivineRPG gives players a separate dream inventory in Vethea and holds their normal items until they leave, so the Vethea charter is crafted inside Vethea from dream materials. The colony's exports never leave the dimension; it earns reputation instead.

### Moving goods between realm colonies

MineColonies warehouses don't share stock between colonies, so the pack offers four routes, from early to late. All of them deliver into a colony's warehouse, so couriers pick goods up as usual.

| Route | Era | How it works | Check |
| --- | --- | --- | --- |
| Trade Post | III | Its station master exports goods to other colonies for trade coins and imports with them; its Outpost claims land up to 800 blocks away, linked by rail | *Verify* that exports reach colonies in other dimensions; if not, it only links colonies inside one dimension |
| Create trains through portals | IV | Portals Relinked links dyed Nether portals as pairs, in one dimension or across two, and lets Create 6 trains pass on 1.21.1 NeoForge | *Verify* that dyed portals light and link in every modded dimension; where they don't, that realm uses the next route |
| Item networks | V | AE2 quantum bridges or Mekanism quantum entangloporters into a warehouse; the MineColonies Compatibility addon links colony storage to item networks | *Verify* AE2 support (the addon notes that its Refined Storage support is unfinished) |
| Planar Courier (pack) | V | A pack building that sends one crate a day between two linked warehouses, costing FE per stack and per dimension crossed | Fallback for any pair the other routes can't connect |

### Raids by realm

- Realm colonies use the raid pool in the table instead of MineColonies' raiders. Raid size and frequency follow MineColonies' own settings and the colony's raid level.
- **Implementation:** a pack mod, or MineColonies CustomRaids if a 1.21.1 NeoForge build exists (*verify*: only a 1.20.1 Forge build was found).
- `skyraiders` stays off globally, and the pack turns sky spawning on only for the Aether and End pools.
- Rift Incursions (X-3) remain the opt-in, harder version and also use these pools.

### Wards

- A Ward is a MineColonies hut (levels 1–5) built by the colony's builder from realm materials.
- **Level 1** protects within the Town Hall's area; **each level** adds 2 chunks of radius; **level 5** covers the whole claim.
- Without a Ward, citizens in a hazardous realm work at half speed and lose happiness every day.
- A Ward never protects players. Players still need their own gadgets and gear.

### Anchors and offline play

- The capital and up to 3 realm colonies can be anchored for free (Player-like Ecology mode, see X-9 Loader budgets), each needing 10 citizens and Town Hall level 3.
- More anchored colonies use the player's normal anchor budget.
- Colonies without an anchor pause when their chunks unload, as MineColonies already does.
- While the owner is offline, raids are capped at one per anchored colony per in-game day.

### Performance caps

- 600 citizens per player across the Federation; 60 per realm colony (100 after Megacity).
- At most 6 anchored colonies per player and 24 per server (configurable).
- **New benchmark run, "Federation":** a 150-citizen capital plus 6 anchored realm colonies of 40 citizens, in 6 dimensions, one player online. Target: average tick under 45 ms on the reference machine.

### Clock test

For every dimension marked "clock test" in the table, a test colony runs for three in-game days. If citizens never work, or never sleep, a pack fix makes colonies in that dimension follow the Overworld's day cycle. If MineColonies already uses the Overworld's time in those dimensions, no fix is needed.

### Federation progression

| Era | Colony step |
| --- | --- |
| I–II | Capital founded; Town Hall to level 3 |
| III | Realm Cartography research; first charters in the Nether and Tier I realms |
| IV | Trains through portals; Tier II realm charters; first specialty buildings |
| V | Item-network links and the Planar Courier; Tier III charters; Wards to level 5 |
| VI | **Colony Seal now needs 4 different realm exports**, so Concordium (and the Primordial crystals) depend on the Federation |
| VII–VIII | Tier IV charters, Federation Council, Megacity |

### Federation milestones

| Milestone | Requirement | Reward |
| --- | --- | --- |
| Charter League | 3 realm colonies | Federation Council hut in the capital (shows all colonies, their needs and raids on one screen) |
| Realm Union | 8 realm colonies, each with a level-3 Ward | Emigration limit doubled; +10% happiness in every member colony |
| Grand Federation | 16 realm colonies | Colony Seal crafted at double speed; realm colonies reach 100 citizens |
| Planar Federation | A colony in every eligible dimension (22 including the Divine Twilight layers) | Title and banner, a Steward Codex chapter, and the Primordial ritual uses 25% less energy |

The Megacity milestones in the Civilisation section apply to the capital.

### Colony mods

| Mod | Decision | Reason |
| --- | --- | --- |
| MineColonies, Structurize, BlockUI, Multi-Piston, Domum Ornamentum | Include (core) | Base mod and its required libraries |
| Trade Post for MineColonies | Include | Trade between colonies, outposts and train stations; built only for 1.21.1 NeoForge |
| Compatibility addon for MineColonies | Include | Links colonies to other mods; citizens can use Silent Gear tools and the blacksmith repairs them |
| Tweaks addon for MineColonies | Include | Extra configuration and custom citizen tools |
| Voyager — End Expeditions | Include (*verify* stability; a new mod) | The End colony's specialty: a Voyager job that returns with End loot |
| ColoniesCreate | Include | Builders construct working Create farms; idle builders help on large builds |
| Portals Relinked | Include | Cross-dimension train links |
| Minecolonies: War 'N Taxes | On; wars follow the server's PvP rules | Taxes, raids between players and war |
| Colony Autopilot | Exclude | It makes every mayor decision, which removes the Steward lane's gameplay |
| Pathfinding Edition for MineColonies | Exclude | Another 1.21.1 pack removed it as incompatible with servers |
| Advanced Colonies | Test only | Replaces citizen AI and pathfinding; high risk of conflict with pack code |
| Colony Limitation | Not needed | The pack sets its own caps; the mod is archived |

### Checks before release

- Save, quit and reload a colony in every eligible dimension (the Nether had save bugs on 1.20.1).
- Run the clock test in every fixed-sky dimension.
- Confirm Trade Post exports and Portals Relinked links across every dimension pair used in the logistics table.
- Run the Federation benchmark.

## Megaprojects and real science

Megaprojects are the pack's largest builds: a fusion tokamak 40–120 blocks across, particle colliders hundreds of blocks in diameter, fission plants, dams and chemical complexes. Each runs on real physics and chemistry, and each can be built by the player or by a MineColonies colony.

### Rules for accuracy without tedium

1. **Real equations, real ratios.** Every reaction balances atom for atom and uses its real catalyst, temperature and pressure. Every machine's size and strength scale the way the real machine does (a collider's energy grows with ring radius times magnet field, for example).
2. **One headline gauge per machine.** The tokamak shows one ignition bar, the collider shows which particles it can reach, a reactor shows how close it runs to its limits. The full physics sits in the Codex for players who want it.
3. **Choices, not bookkeeping.** The interesting decisions are real trade-offs: a bigger ring or stronger magnets, deuterium–tritium or a cleaner fuel, electrolysis or methane reforming. No machine asks the player to balance concentrations by hand.
4. **Every recipe is labelled** *Authentic* (as in industry), *Simplified* (real chemistry, fewer steps) or *Game* (a pack invention, such as realm materials). The label shows in EMI and the Codex.
5. **Dramatic, recoverable failures.** Plasma disruptions, magnet quenches and runaway reactions are real hazards. Each is telegraphed by its gauge, damages equipment rather than wiping the base, and is fixed by repair work.

### One unit convention

- **Energy:** 1 real joule = 2.5 FE. This is the pack's own physics scale, not Mekanism's rate (Mekanism counts 2.5 of its joules per FE); see Units of measurement.
- **Amount:** 1 item, or 1 bucket (1,000 mB) of fluid or gas, is **1 mole** of that substance; 1 mB is 1 millimole. The Codex's slogan: "a bucket is a mole".
- **Energy cost or yield** = real enthalpy per mole × 2.5, divided by the machine's efficiency.

One exchange rate covers both chemistry and nuclear physics. Because nuclear reactions release about a million times more energy per mole than chemical ones, the pack's energy ladder appears without invented numbers:

| Process | Real energy per mole | In game |
| --- | --- | --- |
| Splitting water (2H₂O → 2H₂ + O₂) | 286 kJ per mole of water | About 1.0M FE per bucket of water at 70% efficiency |
| Haber–Bosch (N₂ + 3H₂ ⇌ 2NH₃) | Releases 92 kJ per 2 mol NH₃ | 230k FE of heat per run, recoverable as steam |
| Hall–Héroult aluminium | About 1.3 MJ per mole Al in practice (≈13 kWh/kg) | About 3.2M FE per aluminium ingot |
| Fission fuel (1 mol UO₂, 4% U-235, typical burn-up) | About 0.9 TJ | About 2.3e12 FE of heat over the fuel's life |
| D–T fusion (17.6 MeV per reaction) | 1.7 TJ per mole of tritium | 4.2e12 FE of heat per tritium item |

The largest tokamak (below) burns one tritium item about every 11 seconds, a figure that follows directly from its real power.

### The Stellar Tokamak

The Stellar Tokamak is a doughnut-shaped magnetic fusion reactor, 40 to 120 blocks across, modelled on ITER. ITER's design figures are the reference point: a 6.2 m major radius, about 840 m³ of plasma, a 5.3 T field on axis, and 500 MW of fusion power from 50 MW of heating (Q = 10).

**Shape:** the ring keeps ITER's proportions (major radius about 3.1× the plasma radius, plasma 1.7× taller than wide). Around the plasma sit four layers, each a block type the builder places:

1. tungsten first wall;
2. lithium breeding blanket;
3. steel vacuum vessel;
4. toroidal field coils, in 16 sectors (ITER has 18).

A central solenoid fills the hole, and a cryostat shell surrounds the whole machine.

### How size, magnets and walls set the output

The pack uses three real relationships:

- **Fusion power grows with plasma volume and with the fourth power of the magnetic field** (at fixed plasma pressure ratio). Doubling the field gives up to 16× the power.
- **The first wall limits power.** About 80% of D–T energy leaves as 14 MeV neutrons through the wall, so output is capped by wall area × the wall's neutron load limit: 2 MW/m² for first-build tungsten, 4 MW/m² for Era VIII advanced walls.
- **Bigger machines confine heat longer.** Gain Q rises with size, so small machines need more external heating.

As a result, strong magnets let a small tokamak reach its wall limit, and only a big tokamak can use all of the field. This is the same trade-off real compact high-field designs make.

| Diameter | Plasma radius (major / minor) | Blocks (approx.) | Q | First build, Era VI–VII (NbTi 5.3 T, 2 MW/m²) | Advanced build, Era VIII (REBCO 12 T, 4 MW/m²) |
| --- | --- | --- | --- | --- | --- |
| 40 | 12 / 4 | 19,000 | 15 | 3.7 GW fusion → 1.2e8 FE/t net | 13 GW → 4.1e8 FE/t |
| 60 | 20 / 6 | 44,000 | 30 | 16 GW → 6.4e8 FE/t | 34 GW → 1.4e9 FE/t |
| 80 | 27 / 9 | 79,000 | 50 | 33 GW (wall-limited) → 1.4e9 FE/t | 66 GW → 2.9e9 FE/t |
| 120 | 42 / 14 | 178,000 | Ignited | 80 GW (wall-limited) → 3.9e9 FE/t | 159 GW → 7.8e9 FE/t |

"Net" means after a 40% steam cycle, heating power at 40% wall-plug efficiency, and 2% for magnets and cryogenics. These figures match the pack's energy ladder (Era VI lines about 2e8 FE/t, Era VIII about 1e10 FE/t) without any invented multiplier. The 120-block Era VIII tokamak is the strongest single generator in the pack.

### Fuels

| Fuel | Real basis | Requirement (game) | Power vs D–T | Wall wear | Fuel source |
| --- | --- | --- | --- | --- | --- |
| D–T | Easiest to ignite (around 150 million °C); 17.6 MeV per reaction, 80% in neutrons | Any size | 100% | Full | Deuterium from heavy water; tritium bred in the blanket |
| D–D | Needs several times hotter plasma; half its branches make neutrons | 80+ blocks, 8 T+ | 10% | Half | Deuterium only; simplest logistics |
| D–He³ | Main reaction makes no neutrons; side D–D reactions make a few | 80+ blocks, 12 T | 25% | 5% | He³ from Astral regolith (as on the Moon), plus a trickle from stored tritium decaying |
| p–¹¹B | Neutron-free, but needs roughly ten times the temperature of D–T | 120 blocks, 12 T; Q never above 2 | 5% | None | Hydrogen and boron from borax |

The last three rows are *Simplified*: the requirement thresholds are game choices, but the ordering (D–T easiest, p–¹¹B hardest and cleanest) is real.

### Running it

- **Startup:** fill the cryostat with liquid helium, cool the magnets, pump the vessel down, inject fuel, then heat. The gauge is a single ignition bar (the Lawson triple product: density × temperature × confinement time).
- **Tritium breeding:** each D–T neutron can turn lithium-6 into tritium plus helium-4 (⁶Li + n → T + ⁴He). A blanket of enriched lithium breeds 1.05–1.15 tritium per tritium burned, so after a starting charge the reactor fuels itself if the blanket is kept stocked.
- **Fuel use:** the 120-block D–T machine burns one tritium item about every 11 seconds; the 40-block one about every 8 minutes.
- **Disruptions:** if the gauge leaves its safe band (bad fuel mix, coil fault, too much power), the plasma flickers for 5 seconds as a warning. If not corrected, it disrupts: the plasma dies, nearby first-wall blocks crack, and a restart is needed. Nothing explodes.
- **Maintenance:** first-wall tiles wear with neutron load and must be swapped; a colony's Remote Handler does it, or the player does it during a shutdown.

### Particle accelerators

Three stages, from a fun tabletop ring to real colliders hundreds of blocks across.

| Stage | Era | Machine | Label |
| --- | --- | --- | --- |
| Item accelerator | V | Oritech's particle accelerator: guide rings and motors; a bigger ring allows higher speed; colliding items makes new items | *Game* |
| Proton synchrotron | VII | Pack collider ring, 200–800 blocks across, built underground | *Simplified* |
| Linear collider | VIII | Pack linac: two straight accelerators fired head-on | *Simplified* |

### Ring size × magnet field = energy

A charged particle's momentum in a ring is set by the field and the bending radius: **p \[GeV/c\] ≈ 0.3 × B \[tesla\] × ρ \[metres\]**. Dipole magnets fill about two thirds of a real ring, so ρ is about 0.66 × the ring radius. One block is one metre.

| Ring diameter (circumference) | Copper 1.8 T (VII) | NbTi 8.3 T at 1.9 K (VII) | Nb₃Sn 16 T (VIII) | REBCO 20 T (VIII) |
| --- | --- | --- | --- | --- |
| 200 (628 blocks) | 36 GeV per beam | 164 GeV | 317 GeV | 396 GeV |
| 400 (1,257 blocks) | 71 GeV | 328 GeV | 633 GeV | 791 GeV |
| 800 (2,513 blocks) | 142 GeV | 657 GeV | 1,266 GeV | 1,583 GeV |

The NbTi column is the LHC's technology: its dipoles reach about 8.3 T only when cooled to 1.9 K in superfluid helium. So superconducting rings need a helium cryoplant, and copper rings need far more electricity instead.

**Head-on beats fixed target.** Two beams colliding head-on give a collision energy (√s) of twice the beam energy. A beam hitting a stationary target gives only √(2 × E × target mass): a 1 TeV proton on a still proton gives about 43 GeV. The gauge shows both, so players see why colliders are built.

### Protons or electrons

- **Protons** can go to high energy in a ring, but share their energy among quarks and gluons, so a discovery needs about 8× the particle's mass in √s (a *Simplified* rule).
- **Electrons** use their full energy, but radiate it away on every turn of a ring: loss per turn ≈ 88.5 keV × E⁴\[GeV\] / ρ\[m\]. In an 800-block ring a 31 GeV electron already loses 1% per turn, and a 142 GeV one would lose almost all of it.
- **The real answer is a linear collider:** energy = length × accelerating gradient. Superconducting cavities give about 31.5 MV/m; high-gradient copper about 100 MV/m. A 1,000-block linac reaches 31.5 or 100 GeV.

### Discoveries

Each discovery happens once per team, gives a Codex chapter, a trophy block and Physics Data for the Era VII–VIII research tree. The particle masses are real.

| Discovery | Mass | √s needed: electrons | √s needed: protons (8× rule) | Smallest builds that reach it |
| --- | --- | --- | --- | --- |
| J/ψ (charm) | 3.1 GeV | 3.1 GeV | 25 GeV | Any ring |
| Υ (bottom) | 9.5 GeV | 9.5 GeV | 76 GeV | Any electron ring; 400-block copper ring for protons |
| W and Z bosons | 80 and 91 GeV | 91 GeV | 730 GeV | 200-block REBCO or 800-block NbTi ring; or two 500-block linacs at 100 MV/m |
| Higgs boson | 125 GeV | 216 GeV (made together with a Z) | 1,000 GeV | 400-block Nb₃Sn or 800-block NbTi ring; or two 1,100-block linacs at 100 MV/m |
| Top quark pair | 2 × 173 GeV | 345 GeV | 2,760 GeV | 800-block REBCO ring (the capstone); or two 1,750-block linacs |

### What colliders produce

- **Antiprotons:** a proton beam above about 5.6 GeV on a fixed target makes antiprotons (6 proton masses is the real threshold). They are stored in Penning traps and packed into antimatter pellets. This is a second antimatter source in Era VII, costing more energy per pellet than Mekanism's SPS but without its 2 mB/t ceiling.
- **Spallation neutrons:** a proton beam on a tungsten or lead target releases neutrons. These breed tritium from lithium-6 (the tokamak's starting charge) and uranium-233 from thorium, as in real accelerator-driven designs.
- **Physics Data:** research points for the Era VII–VIII tree (REBCO magnets, advanced first walls, Penning traps, linac cavities).

### Running it

- **Build underground,** as the LHC is about 100 m down: deepslate depth keeps the ring off the surface. Create tunnel-boring contraptions dig the ring.
- **Power:** each copper magnet block draws about 20k FE/t; a superconducting one draws about 2k FE/t plus its share of the cryoplant. An 800-block ring has about 1,700 magnet blocks.
- **Quench:** if helium runs low or the beam strays, a magnet loses superconductivity. The beam dump fires; if there is no beam dump, the beam cuts a short telegraphed line of blocks. The sector then has to warm up and re-cool before running again.

### Other megaprojects

| Project | Era | Size | Real basis | What it gives | Built with |
| --- | --- | --- | --- | --- | --- |
| Hydroelectric dam | III–IV | Dam 20–80 blocks high across a river valley | Power = water density × g × flow × height × turbine efficiency (about 90%) | A 60-block dam with 20 m³/s of flow gives about 10.6 MW, so 1.3M FE/t. Height and flow both matter | Pack multiblock; Create water wheels for small builds; concrete from the cement works |
| Fission plant | V | Reactor up to 32 × 48 × 32 plus turbine hall | Fuel item energy set to real burn-up (about 2.3e12 FE per fuel item, see the unit table) | 1e8–5e8 FE/t; spent fuel needs a shielded vault | Extreme Reactors (hardened reactor) + Create: Massive Turbines or Extreme Reactors turbines |
| Enrichment hall | V | Rows of centrifuges | Uranium hexafluoride gas spun in a cascade; natural uranium is 0.72% U-235, reactor fuel about 4%; each stage enriches a little, so about 7 enriching stages are needed | Reactor-grade fuel | Mekanism isotopic centrifuges arranged as a cascade (*Simplified*) |
| Heavy-water plant | VI | Tall exchange towers | Natural hydrogen has about 1 deuterium atom per 6,400; hot and cold towers swap deuterium between water and hydrogen sulphide (Girdler process), then distillation and electrolysis finish it | Deuterium for the tokamak | Pack multiblock + Mekanism electrolysis |
| Lithium-6 plant | VI | Process hall | Natural lithium is about 7.6% lithium-6; breeding blankets need it enriched | Blanket lithium | Pack multiblock; the mercury-based route is faster but adds mercury pollution to the hazard meters |
| Cryoplant and air separation | VI | Cold box tower + compressors | Liquefied air is distilled into nitrogen (78%), oxygen (21%) and argon (0.93%); helium comes from natural gas pockets and is cooled to 4.2 K, or 1.9 K for superfluid | Oxygen, nitrogen, argon, liquid helium for magnets | Pack multiblock with Mekanism Elements gases |
| Superconductor works | VI–VIII | Wire mill + furnace | NbTi wire is drawn ductile; Nb₃Sn wire is wound first, then baked at about 650 °C for days to form the brittle superconductor; REBCO is a thin ceramic tape | Magnet coils for the tokamak and colliders | Pack recipes; Nb₃Sn bakes for one in-game day |
| Chemical complex | III–VI | Process units joined by pipes | The industrial processes in the chemistry catalogue below | Every bulk chemical in the pack | Mekanism, Mekanism Elements, Azeotrope, Immersive Engineering |

**Dam flow:** the intake counts flowing water blocks across its gate; each counts as about 1 m³/s (*Simplified*). A wider, deeper river gives more flow.

### Chemistry catalogue

The core industrial processes, each *Authentic* unless marked. Conditions are the real industrial ranges; machines show only "conditions met" or which one is missing.

| Process | Equation | Conditions | Era | Feeds | What makes it fun |
| --- | --- | --- | --- | --- | --- |
| Iron smelting and steel | Fe₂O₃ + 3CO → 2Fe + 3CO₂; oxygen blown through the iron burns off carbon | Blast furnace; oxygen converter | II | Steel | Coke quality and the oxygen blow decide grade |
| Cement | CaCO₃ → CaO + CO₂ | Kiln around 900 °C | III | Concrete for dams and tunnels | Releases CO₂ (pollution) |
| Chlor-alkali | 2NaCl + 2H₂O → Cl₂ + H₂ + 2NaOH | Electrolysis cell with a membrane | III | Chlorine, lye, hydrogen | Three useful products from salt water |
| Sulphuric acid (contact) | S + O₂ → SO₂; 2SO₂ + O₂ ⇌ 2SO₃; SO₃ into acid, then water | Vanadium oxide catalyst, about 450 °C | III | Acid for ores, batteries | Heat released can run the plant's own turbine |
| Water electrolysis | 2H₂O → 2H₂ + O₂ | Electrolyser, 286 kJ per mole of water | III | Hydrogen (clean route) | The expensive but clean choice |
| Steam methane reforming | CH₄ + H₂O → CO + 3H₂, then CO + H₂O → CO₂ + H₂ | Nickel catalyst, 700–1,000 °C | IV | Hydrogen (cheap route) | Cheap hydrogen, but every batch emits CO₂ |
| Haber–Bosch | N₂ + 3H₂ ⇌ 2NH₃ | Iron catalyst, 400–450 °C, 150–300 bar | IV | Ammonia, fertiliser | About 15% converts per pass, so unreacted gas loops back: a satisfying recycle loop |
| Ostwald | 4NH₃ + 5O₂ → 4NO + 6H₂O; 2NO + O₂ → 2NO₂; 3NO₂ + H₂O → 2HNO₃ + NO | Platinum–rhodium gauze, about 900 °C | IV | Nitric acid, fertiliser | The NO that comes out at the end loops back too |
| Alumina and aluminium | Bauxite + NaOH → alumina (Bayer); 2Al₂O₃ + 3C → 4Al + 3CO₂ (Hall–Héroult) | Molten cryolite around 960 °C; carbon anodes burn away | IV | Aluminium | Power-hungry: about 3.2M FE per ingot, so it belongs next to a dam |
| Silicon to chips | SiO₂ + 2C → Si + 2CO; purified through trichlorosilane; grown as a single crystal; sliced into wafers | Arc furnace about 2,000 °C; crystal puller | IV–V | Circuits (*Simplified* lithography) | Purity tiers matter here: metallurgical, solar, electronic |
| Plastics | Ethane or naphtha cracked to ethylene; ethylene polymerised | Steam cracker about 850 °C; catalyst | IV | Plastic for PneumaticCraft and cables | One cracker feeds many factories |
| Titanium (Kroll) | TiO₂ + 2Cl₂ + C → TiCl₄ + CO₂; TiCl₄ + 2Mg → Ti + 2MgCl₂ | Argon atmosphere, 800–850 °C | V | Titanium for jet packs, pressure parts | Electrolysing MgCl₂ returns magnesium and chlorine: a closed loop |
| Uranium fuel | Ore → yellowcake (U₃O₈) → UF₆ gas → enrichment → UO₂ pellets | Fluorination; centrifuge cascade | V | Fission fuel | The cascade hall is a megaproject of its own |
| Tritium breeding | ⁶Li + n → T + ⁴He | Tokamak blanket or spallation target | VII | Fusion fuel | Self-sustaining once started |
| Realm alloys and Fused Alloys | Realm metal + catalyst | As in the elements map | V–VI | Gadgets, gear, crystals | *Game*: realm materials are invented |

**Keeping it fun:**

- Purity has three tiers only (technical, high, electronic), never a percentage to manage.
- Each process has one optional optimisation: a better catalyst, heat recovery, or a recycle loop that raises yield. The base process always works.
- By-products are real and useful (hydrogen from chlor-alkali, heat from the contact process), so good designs feel clever rather than tidy.
- CO₂, mercury and acid gases feed the pack's hazard meters as pollution; scrubbers and clean routes clear it.

### Building megaprojects with a colony

Every megaproject, and every large structure in the pack, can be built in one of three ways:

- **By hand.**
- **Create schematicannon:** fast, but the player supplies everything and places the cannon.
- **A MineColonies colony:** slower, but the colony does the building and then runs the plant.

No route gives a better machine. The colony route trades time for effort and comes with an operating crew.

**What MineColonies already does:** builders will build any structure the player scans, as well as huts and decorations. A builder only works within 100 blocks of its hut. Large builds therefore need the Site Office below.

### Blueprints in sectors

Each megaproject ships as a blueprint set split into sectors:

| Project | Sectors |
| --- | --- |
| Tokamak | 16 coil sectors, then the central solenoid, then the cryostat shell |
| Collider | Arc cells of 32 blocks, plus straight sections for injectors, detectors and the beam dump |
| Linac | Cryomodule sections of 16 blocks |
| Dam | Foundation, then the wall in 10-block lifts, then the turbine hall |
| Chemical units | One blueprint per process unit |

Smaller pieces let several builders work at once and keep each blueprint within Structurize's limits (*verify* the maximum blueprint size).

### The Site Office (pack hut)

- **Placement:** placed at the project. Builders assigned to it measure their 100-block range from the office, not from their hut. A collider needs one office per 200 blocks of ring.
- **Claim:** the office claims a 2-chunk construction corridor along the blueprint, even outside the colony's normal borders. An 800-block ring is bigger than MineColonies' 20-chunk maximum claim, so it needs this corridor.
- **Level:** each office level adds one builder slot, up to 5. With ColoniesCreate, idle builders can also help as extra hands, up to 2 per site.
- **Supplies:** materials come through the colony's request system and warehouse. Colony crafters make the parts: the blacksmith makes coil casings, the mechanic makes cryomodules, the glassblower makes viewports. These use MineColonies crafter recipes with building-level requirements.

### Commissioning and crews

- After the last sector, a **Commissioning** work order runs a short checklist: vacuum test, coil test, cooling test, first beam or first plasma. A failed check names the sector to fix.
- New pack jobs keep it running:
  - the **Reactor Operator** keeps the gauge in its safe band (disruptions become rare);
  - the **Remote Handler** swaps first-wall tiles and failed magnets during shutdowns;
  - the **Cryogenic Technician** keeps helium topped up.
- A player can do all of this by hand instead.

### Build time

Build time is roughly the number of blocks ÷ (builders × each builder's placing rate). The placing rate must be measured in testing (*verify*). Target: a 40-block tokamak (about 19,000 blocks) in about 2 in-game days with 5 builders; a 120-block tokamak (about 178,000 blocks) is a project of several real play sessions.

### Megaproject and chemistry mods

| Mod | Decision | Role and reason |
| --- | --- | --- |
| Oritech | Include | Era V item accelerator (rings, motors, collisions) and other animated machines; has a NeoForge 1.21.1 build |
| Extreme Reactors | Include | Era V fission plant; the hardened reactor goes up to 32 × 48 × 32. Fuel energy retuned to real burn-up through its config (*verify* the option exists) |
| Create: Massive Turbines | Include | Steam turbine halls for fission and fusion heat; needs Create 6.0.10 or later |
| Mekanism Elements | Include | Nitrogen chain (ammonia, nitric acid), helium, noble gases with real properties |
| Azeotrope | Include (candidate) | Over 450 recipes, each labelled authentic, simplified or fictional, with realistic temperature and pressure ranges; FE powered. *Verify* that its pollution system can feed the pack's hazard meters instead of running separately |
| ChemLib NeoHaul | Include (library) | All 118 elements as items, so tags line up across mods |
| Pharmacology | Exclude from core | Simulates real substances in fine detail; its own description says it is the wrong mod for players who want numbers to go up. Possible as an optional server add-on |
| Alchemistry | Exclude | Breaks any item into elements and rebuilds it, which defeats the value graph and the Replicator's pricing |
| Kollider | Not needed | A Mekanism-based collider whose speed also scales with ring size; Oritech covers the early ring, and the pack mod covers the large ones |
| Bigger Reactors Rework, Colossal Reactors, Just Reactors | Not needed | Overlap with Extreme Reactors |

### Pack code needed

- **Megaprojects mod:**
  - tokamak and collider multiblocks, validated by ring geometry, not a fixed shape;
  - linac, dam, heavy-water, lithium and cryoplant multiblocks;
  - Site Office hut and the four crew jobs.
- **Unit convention:** a recipe datapack applying 1 item = 1 mole and 2.5 FE per joule; a script checks every recipe for balanced atoms and real enthalpy.

### Checks

- Recompute the tokamak and collider tables from the formulas at pack build, so that a config change can't drift from the physics.
- Load test: an 800-block collider ring and a 120-block tokamak running in one world, both anchored. Target: average tick under 45 ms.
- Colony test: a Site Office building a 40-block tokamak with 5 builders, timed.

## Lore chapters, NPCs and the dragon-mount quest

The story runs in eight chapters, one per era. Each chapter is an FTB Quests chapter with an Easy NPC who gives it, and its last quest opens the next era.

| Era | Chapter | Given by | What it's about | Ends when |
| --- | --- | --- | --- | --- |
| I | Landfall | The Archivist | Survive, settle, find the Codex | First colony charter |
| II | Old Roads | The Archivist | Ruins of an older civilisation; first machines | First realm portal lit |
| III | Doors | Realm guides | The Tier I realms and their minerals | First Tier I alloy block |
| IV | The Federation | The Federation Envoy | Colonies in several realms; trade and Wards | Federation founded |
| V | Otherside | Realm guides | Tier II–III realms; who built the doors | First Tier III alloy block |
| VI | Primordial Signs | The Dragon Warden | Signs of the Primordial Dragon; first crystal | First crystal made |
| VII | A Star in a Bottle | The Federation Envoy | Megaprojects: tokamak and collider | Tokamak runs at Q 15 |
| VIII | Genesis | The Dragon Warden | The ritual and the 256 dragons | First Primordial Dragon killed |

**Dragon-mount quest.** It opens after Chapter VIII starts and uses Dragon Mounts Remastered for the mount.

1. Kill any Primordial Dragon. Each one drops a Dragon Bond Shard, added by LootJS outside the 16 HNN drop types so predictions stay clean.
2. Bring three shards and four alloy blocks to a Draconic-powered incubator (a Custom Machinery machine). The alloys' tiers set the egg's element.
3. Raise the hatchling with Dragon Mounts Remastered's growth stages.
4. Ride it once the Flight skill in Project MMO reaches the level for aerial combat.

## Systems and release

### FTB Quests chapter map

- **One chapter per era and lane:** 8 eras × 3 lanes = 24 chapters, plus one chapter per realm (16), one for the Primordial Dragon, and one for the Codex and settings. That makes 42 chapters.
- **Gates:** each era chapter's final quest needs the era's milestone (as listed in the era sections); lanes inside an era are optional and never block each other.
- **Realm chapters** hold the Conquest and Survey objectives from the realm audit and award the Eye.
- **Rewards:** quest rewards never give class F items, alloys or crystals, only tools, samples and cosmetics, so quests guide rather than pay.

### Codex and accessibility

- The Codex is a Patchouli or Modonomicon book with one page per mechanic (about 90 mechanics plus the 16 modules and 16 realms).
- Every hazard meter, status and telegraph has a symbol and a text label, never colour alone.
- Every attack telegraph has a sound cue and a subtitle.
- A **reduced-flash** option replaces flashes with outlines.
- A **telegraph scale** option (100–200%) makes warnings longer for players who need it. It doesn't change damage, and boss leaderboards record the setting.

### Loader UI and budget display

- The anchor menu shows its mode (Redstone and Machines, Full, Player-like Ecology), chunk count and estimated tick cost.
- A server-wide budget bar shows each player's share and the pack total; a red mark shows when the scheduler is throttling.
- Admins get a `/pack loaders` command listing every anchor by owner, mode and cost.

### Scheduler job classes

| Class | Examples | Priority under load |
| --- | --- | --- |
| Critical | Player-facing machines, colony guards, boss arenas | Never throttled |
| Production | Mekanism, IE, MI, Create contraptions in loaded chunks | Throttled last, to 50% at worst |
| Background | Replicator, Bio-Spawner, HNN, Mystical Agriculture growers | Throttled first, down to 10% |
| Cosmetic | Particle machines, displays | Paused under load |

The scheduler only throttles pack machines. Other mods' block entities are left to the server and to NeoForge's own tools.

### PvP ruleset

- PvP is opt-in per player (a flag) and on by default only in arenas.
- In PvP: Discipline passives at 50%, gadget strength at 50%, no Exposed bonus, and no one-shot attacks (damage capped at 60% of max health per hit).
- **Arena kit:** a fixed loadout per Discipline at Tier II level, so arena fights test skill, not progress.

### Save migration and lockfile

- A lockfile pins every mod by version and file hash; a pack update only changes the lockfile through a reviewed change.
- Every update that adds, removes or renames a registry ID ships a migration datapack (remapping missing IDs) and a world backup prompt.
- Removed mods leave a placeholder item that the player can trade in for the value-graph equivalent.

### Benchmark matrix

| Run | Setup | Target |
| --- | --- | --- |
| Boot | Client and server start | Under 3 minutes on the reference machine; under 12 GB RAM client side |
| Exploration | One player flies 10,000 blocks in each of 4 realms | No chunk-gen stall over 2 s |
| Base | Reference Era VI base, 4 players | Average tick under 35 ms |
| Colony | 150-citizen colony anchored | Average tick under 40 ms |
| Boss | Primordial fight, 4 players, worst module combination | No frame drop below 40 FPS on the reference GPU |

Each content wave runs the full matrix; a failing run blocks release of that wave. The reference machine is fixed in the release notes.

## Travel network

Fast travel is a tiered network, not a free button. Every jump costs something, scales with distance, and gets dearer across dimensions. Three tiers, each unlocked by an era:

| Tier | Era | Built from | Range | Cost | Cooldown |
| --- | --- | --- | --- | --- | --- |
| Waystone | I | Waystones | Same dimension only | XP scaled by distance, plus FE from a Waystone Capacitor under the stone | 30 s, plus 1 s per 10 blocks (Waystones Cooldown) |
| Relay Gate | III | Mekanism Teleporter, Federation Relay | Any loaded dimension the team has a gate in | FE by distance; ×4 across dimensions | 60 s, plus 60 s across dimensions |
| Rift Anchor | VI | Pack item on a Flux network | Any realm, one anchor per player | 1 GFE per jump from the shared battery | 10 min |

**Waystones settings.** Its `warpRequirements` list takes rules such as `scaled_add_xp_cost(distance, …)` and `add_cooldown(…)`. The pack sets: distance XP on, interdimensional warps off until Era III, the inventory-button warp off, global waystones charged like any other. Warp stones and scrolls keep their durability cost. Waystones Cooldown adds a base cooldown, distance scaling, a no-cooldown radius of 100 blocks and a penalty for dimension changes.

**Why FE.** Waystones has no energy input of its own, so a pack hook (KubeJS) adds the Waystone Capacitor: a block placed under a waystone that holds 1 MFE and pays 2 FE per block jumped. A dry capacitor refuses the warp. This ties early travel to the Era II grid and gives towns a reason to run power lines to their stones.

**Combat lock.** No teleport longer than 64 blocks, and no change of dimension, works within 15 s of taking damage from a player or a boss, so nobody escapes a fight by teleporting. Blinks of 8 blocks or less count as mobility, not travel: they share the 3 s mobility cooldown instead.

**Every teleport source follows these rules.** A free teleport anywhere in the pack would make the tiers pointless, so each source is configured or limited:

| Source | Mod | Rule in this pack |
| --- | --- | --- |
| Waystones, warp stones, warp scrolls, warp plates | Waystones | Waystone tier: XP, FE and cooldowns; same dimension until Era III; the inventory warp button is off |
| /home, /warp, /spawn, /back, /tpa, /rtp | FTB Essentials | Off for players (admins keep them); beds and waystones replace homes |
| Tempad | Tempad | Relay Gate rules: FE by distance, the combat lock, other dimensions only from Era III |
| Teleporter and Portable Teleporter | Mekanism | Relay Gate tier, set in Mekanism's config: FE by distance, ×4 across dimensions |
| Teleport and Recall spells | Iron's Spells | Short Teleport is mobility (3 s cooldown); Recall is travel: the combat lock, and no other dimension before Era III |
| Blink glyph, warp scrolls and portals | Ars Nouveau | Blink is mobility; warp scrolls and portals follow the travel rules |
| Ender pearls, chorus fruit | Vanilla | Unchanged (short range); pearls can't land inside arena walls or anti-teleport plating |
| Void Tether, Horologe core rewind | Pack gadget, Primordial core | Void falls always return you; the low-health trigger obeys the combat lock; the 3 s rewind is mobility |
| Nether and realm portals, Ad Astra rockets, Compact Machines | Several | Normal travel, but entering one is blocked by the combat lock |
| Waystone Capacitor, Relay Gate, Federation Relay, Rift Anchor | Pack items | As in the tiers above |

## No infinites

Nothing in survival scales without limit, and **one ruleset covers PvE and PvP**: armour, enchantments, gadgets and effects protect the same against a zombie and a player. Each value that can stack has a ceiling, enforced by a pack hook that clamps the attribute or refuses the item. Creative-only items (creative energy cells, creative tanks, creative AE2 cells, Mekanism creative bins and the like) have their recipes removed and are stripped from loot.

| Value | Ceiling | How it is held |
| --- | --- | --- |
| Damage per hit | 10,000,000, a safety ceiling only | Attribute clamp |
| Protection enchantments | 50% on their own | Clamp on the enchantment total |
| Armour, toughness and Protection together | 60% at first; 75% after a realm dragon victory; 90% only after a Primordial dragon victory (an Assisted or party win counts) | Per-player Armour Ceiling attribute, raised by milestones |
| Partial nullification | 60% of each hit at the top tier, before armour | Gadget hook |
| Full nullification | 100% of a hit, but only up to a damage budget per minute: 1,000 / 10,000 / 100,000 by tier | Gadget hook; 1 MFE per point cancelled |
| Everything else combined | 96% at most (60% partial, then 90% armour) | Follows from the caps above |
| Max health | 200 (100 hearts) | Attribute clamp |
| Healing and life steal | 20% of max health per second | Rate limit |
| Movement speed | 3× walking; flight 4× | Attribute clamp |
| Enchantment level | 20, and only as high as the anvil tier allows | Apothic Enchanting config, anvil tiers, library cap |
| Durability | No item is unbreakable without upkeep; Unbreaking caps at X, and "unbreakable" gear drains FE per use | Pack hook |
| Energy storage | No infinite cells; the biggest single store is a Draconic tier-8 core | Recipe removal |
| Item storage | Infinity and creative cells removed; every drive has a byte cap | Recipe removal |
| Time acceleration | Tick accelerators cap at 4× and cost FE per tick | Config |
| Spawners | Every mob farm pays FE per spawn | Config |
| Proficiency and grade bonuses | Count toward the same ceilings | Attribute clamp |

The caps also hold in the replicator: a copied item keeps its stats but can never pass a ceiling.

**What "no infinites" covers.** The rule is about values that could otherwise grow without end: damage, protection, health, healing, speed, durability, enchantment levels and stored energy or items. Renewable sources stay normal: cobblestone generators, solar panels and mob farms still produce forever, at a cost. Revives from Lifeline gadgets set health directly and are not healing, so the healing cap doesn't block them.

## PvP balance

PvP is a contest of choices, not gear numbers. The protection rules are the same as in PvE, with no PvP-only damage scaling. Every weapon family has a job, a strength and a counter, and Better Combat movesets give each its own timing.

| Family | Job | Strong against | Weak against |
| --- | --- | --- | --- |
| Swords | All-rounder with parry | Daggers, spears | Axes |
| Axes | Break shields, pierce armour, drain gadget batteries | Swords, shields, gadget tanks | Daggers, bows |
| Daggers | Fast hits, backstab bonus | Axes, casters | Swords, maces |
| Spears and polearms | Reach; keep foes at bay | Swords, rushers | Daggers that close in |
| Maces | One decisive smash from height | Anyone caught below | Bows during the dive, Kinetic Wards, open sky |
| Bows and crossbows | Range; falloff past 40 blocks | Maces in the air, axes | Shields, mobility |
| Spells | Area, control, burst | Groups, heavy armour | Daggers and axes (interrupt on hit) |
| Gadgets | Defence, mobility, traps | Burst builds | EMP and axes |

**The mace is meant to kill.** A full smash with Density one-shots any player whose defences are down, drained or not worn. Against a full defence it still lands, because a Kinetic Ward only halves the fall bonus and a Nullifier only covers its budget for the minute. The fight becomes wearing that defence down first: spend the Nullifier's budget with lighter hits, drain the battery with axes or an EMP, then dive. Defenders answer by shooting the dive, wearing a Ward, or raising a shield in time. A missed smash leaves the attacker on the ground with no momentum. A geared player can deal far more damage than they can take, so near-unkillable defence is a fair trade.

**Targets.** In a ground fight, two players in equal gear need 6–10 s to trade a kill. Burst comes from setups (mace dives, spell combos, backstabs), not from stat stacking.

**Mobility.** Dashes and blinks share a 3 s cooldown. Teleporting is locked for 15 s after combat damage (Travel network).

**Classes.** Each of the eight Disciplines beats one and loses to one (*proposal*, to confirm in duels):

| Discipline | Beats | Because | Loses to |
| --- | --- | --- | --- |
| Ranger | Skyknight | Arrows on the dive line; gliders take +25% from projectiles | Artificer |
| Skyknight | Arcanist | Dives punish casters who stand still | Ranger |
| Arcanist | Vanguard | Reactions and roots go around shields and heavy armour | Skyknight |
| Vanguard | Duelist | Shield bash and posture resistance beat light weapons | Arcanist |
| Duelist | Stalker | The wide parry window punishes backstab openers | Vanguard |
| Stalker | Summoner | Kills the commander behind the summons; halved detection | Duelist |
| Summoner | Artificer | Many summons overrun the gadget Heat budget | Stalker |
| Artificer | Ranger | Blink, Grav Anchor and the Nullifier blunt arrows | Summoner |

**Opting in.** PvP is opt-in per player through PvP Flag, set so a hit lands only when both players have PvP on. Teammates never hurt each other, claimed land is safe, and Arena Core arenas switch PvP on for everyone inside.

**Combat logging.** Logging out within 15 s of PvP damage leaves the player's body in the world for 15 s, where it can be killed and dropped as normal (pack code; no NeoForge 1.21.1 mod does this without other changes the pack rejects).

## Combat styles

The pack supports several expressive ways to fight, each with a counter.

| Style | How it works | Built from | Counter |
| --- | --- | --- | --- |
| Elytra macing | Climb, dive, cut speed at the last moment, smash | Aileron, Do a Barrel Roll, Elytra Slot, mace with Density and Breach | Bows on the dive line, Kinetic Ward, fighting under cover |
| Wind pogo | Wind charges reset falls for chained smashes | Vanilla wind charges, mace | Interrupt the chain; spears keep distance |
| Riptide strike | Riptide in rain or water, straight into a smash | Better Tridents, mace | Fight on dry ground |
| Wall-runner | Wall jumps to backstab from odd angles | Wall-Jump TXF, daggers | Open ground, area spells |
| Shield wall | Shield bash and slow advance with a polearm | Better Combat, shields, spears | Axes, flanking |
| Battery tank | Stacked defence gadgets soak a burst | Artifact gadgets | EMP charges, axes, sustained damage |
| Jet archer | Jetpack kiting with a bow | Iron Jetpacks, Create Jetpack, Archers | Fast flyers, mace from above |
| Combo caster | Root or freeze, then a heavy hit | Iron's Spells, any heavy weapon | Purifier Coil, interrupt on hit |

### Is each style fair?

A style that needs more skill may pay off more, as long as it can be countered and a less skilled player still has a solid option. Reviewed against those rules:

| Style | Skill needed | Payoff | Verdict | Fix |
| --- | --- | --- | --- | --- |
| Elytra macing | Very high | Highest burst in the pack | Fair: hard to land, many counters, a miss is punished | Gliding players take +25% from projectiles (in PvE too), so archers are a real answer |
| Wind pogo | High | Chained smashes | Too strong indoors, where it is hard to answer | In combat, wind charges share the 3 s mobility cooldown |
| Riptide strike | Medium | Burst, only in rain or water | Fair; situational | None |
| Wall-runner | Medium to high | Backstabs from odd angles | Fair | None |
| Shield wall | Low | Steady, safe trades | Fair; the beginner's style | Shield blocks raise proficiency faster, so new players progress |
| Battery tank | Low skill, high wealth | Near-unkillable for a while | Risks being bought rather than earned | Defence costs attack: for 3 s after any defence gadget fires, the wearer deals 15% less damage |
| Jet archer | Low to medium | Safe kiting | Frustrating to fight if endless | Jetpacks overheat after 30 s of combat flight; bows still lose damage past 40 blocks |
| Combo caster | Medium | Lock and burst | Stun-locks are unfair to anyone | Control fades: after a root, freeze or stun, the next lasts half as long, then the target is immune for 4 s (mobs too) |

The high-skill styles (macing, pogo, wall-running) hit hardest. Shield wall and battery tank give low-skill players a sturdy option without out-damaging skilled players.

## Gear grades and proficiency

Gear has a maker and a history. Two systems give it that, both permanent.

### Weapon and armour grade

Every crafted weapon, tool and armour piece gets a grade when it is made, via Quality API. The grade depends on the crafter's Smithing level in Project MMO (smithing, forging and repairing raise it). The grade stays for the life of the item, survives repairs and upgrades, and shows the maker's name in the tooltip.

| Grade | Damage | Attack speed | Ability cooldown | Durability | Odds at Smithing 0 / 25 / 50 |
| --- | --- | --- | --- | --- | --- |
| Crude | −10% | −5% | +10% | −25% | 30% / 5% / 0% |
| Common | ±0 | ±0 | ±0 | ±0 | 60% / 45% / 20% |
| Fine | +5% | +3% | −5% | +15% | 10% / 35% / 40% |
| Superior | +10% | +6% | −10% | +30% | 0% / 14% / 30% |
| Masterwork | +15% | +10% | −15% | +50% | 0% / 1% / 10% |

**Automation.** Gear made by machines or autocrafting comes out Common. A colony Blacksmith's hut makes gear at a grade set by the citizen's skill and the hut level, up to Superior. Masterwork comes only from players. That gives master smiths a trade: Lightman's shops can sell graded gear, and the grade and maker's mark set the price.

### Weapon proficiency

Each player has a proficiency level for every weapon family, tracked as a Project MMO skill: swords, axes, daggers, spears, maces, bows, crossbows and shields. Spell schools use the Iron's Spells skill trees. Proficiency rises by landing hits on real opponents; training dummies count only up to level 10.

Each proficiency level gives +0.5% damage, +0.3% attack speed and −0.5% ability cooldown with that family, up to level 50 (+25%, +15%, −25%). Higher levels also unlock moves: a sword riposte at 20, a mace air-brake at 30, a dagger vanish at 40. Bonuses count toward the ceilings above.

A Masterwork mace in the hands of a level-50 mace user is the strongest version of that weapon in the pack. The same weapon handed to a novice is just a good mace.

## Player routes

The pack should work for every kind of player: someone who dislikes tech, someone who dislikes magic, someone who struggles with bosses or PvP, a builder, a trader. The rule is that **every era gate has at least two ways through**, and nobody is forced into a playstyle they don't enjoy except the few boss fights the story needs. Those fights get an easier mode.

### Who plays, and how they get through

| Player | Avoids | Their route |
| --- | --- | --- |
| Magic and nature player | Machines and wiring | Magic or colony versions of every tech step; magic generators produce FE; the colony builds and runs the late-game machines |
| Engineer | Spells and rituals | Tech or colony versions of every magic step; gadgets cover what spells do |
| Builder and mayor | Combat and grinding | MineColonies does the work: guards, expeditions, crafting, megaprojects; bosses on Assisted mode |
| Explorer | Bases and automation | Realm Eyes, expedition contracts, loot and map rewards; sells finds on the market |
| Trader | Doing every system alone | Lightman's shops sell boss materials, graded gear, enchanted books and Eyes between players |
| Casual or low combat skill | Hard fights | Lower World Tier, Assisted bosses, shield-wall style, Dampener and Lifeline gadgets |
| PvP fan | Slow PvE | Arena Core tournaments and team PvP from Era I |
| PvP-averse | Being attacked | PvP is opt-in per player (PvP Flag); claimed land is safe; no rewards are PvP-only |
| Solo player | Group content | Bosses scale with party size, so solo is never the hard mode |
| Short sessions | Long chains | Quests come in small chapters; nothing decays while offline |

### Era gates with two or more routes

| Gate | Original requirement | Other routes |
| --- | --- | --- |
| Era I exit | One Create machine processes 64 items | A magic processor (Ars, Botania, Occultism spirits) or a colony worker processes 64 items |
| Era II exit | Grid milestone (FE) | The same FE amount from magic generators, or a colony power-plant hut |
| Era III Eyes | Realm progress | Each Eye also comes from a colony expedition contract or a realm survey quest chain; the realm boss route gives extra loot |
| Era IV exit | The Dragon slain | Assisted mode or a party victory counts |
| Era V exit | First Primordial victory | Assisted mode or a party victory counts |
| Era VI exit | Stellar Tokamak runs for 10 minutes | The colony builds and runs it as a megaproject; the player orders and supplies it |
| Era VII exit | Replicator and synthesis chamber, 100 jobs each | Colony-run, or bought as a service from another player's machines through Lightman's |
| Magic steps (e.g. Disciplines) | Spell or ritual | A tech or gadget equivalent with the same effect |

The late eras are tech-themed by design: fusion and replication are the story. A player who dislikes machines still reaches them, because the colony operates the machinery.

### Bosses without frustration

Some bosses are part of the story and can't be skipped. They can be made easier:

- **Assisted mode.** Chosen at the boss's summon point: 50% health, 40% less damage, longer warnings before big attacks. The progression item always drops, and an Assisted win counts as an authentic victory, Armour Ceiling milestones included. Assisted wins give half the loot rolls and no trophy or title.
- **Party scaling.** Boss health scales with the number of players, so friends can carry a weaker player, and a solo fight is no harder than a group fight.
- **Colony escort.** MineColonies guards and Occultism spirits can join a boss fight as allies.
- **Better gear without the boss.** Boss-tier materials can be bought on the market, earned by colony expeditions or crafted at a higher material cost. A player who avoids bosses can still enter the unavoidable ones well geared.
- **Retry, not punish.** Dying to a story boss returns the player to the arena entrance with their gear (Corpse), and the boss resets.

## Enchanting beyond vanilla

Apothic Enchanting raises the table to level 100 and lifts most enchantment maximums. The pack caps every enchantment at 20 and splits the top end in two:

- **The table** gives up to about half the cap (for example Sharpness X).
- **Levels above that** never come from the table. The first copy of each higher level is found: realm loot, boss drops, Rift Incursion rewards and the deepest structures. Level 16–20 books drop only in Era V–VIII realms and from the Primordial dragon line.

**Copying.** The Library of Alexandria stores up to level 31, and its maximum known level is the highest level ever inserted. One found level-20 book therefore unlocks copies of that level. A copy is paid in points, and a level-n book is worth 2ⁿ⁻¹ level-one books, so level 20 needs 524,288 points. That turns top-level copies into a colony industry (an Enchanter's hut and a book farm), not a click. The Enchantment Library (cap 16) remains the early storage block.

**Unique enchantments.** Enchantments in 1.21 are data files, so the pack adds its own alongside Apothic's and Just A Lot More Enchantments:

- **Realmbound:** +damage and +reduction in one chosen realm, none elsewhere.
- **Resonant:** each hit charges the gadget battery a little.
- **Anchored:** knockback resistance that scales with standing still.
- **Cartographer's:** pickaxe; marks the nearest ore of the mined type on the map.
- **Oathkeeper:** weapon; more damage while defending a colony's claimed land.
- **Phoenix Bond:** chestplate; Lifeline cooldowns recover 25% faster.

Each unique enchantment caps at V and is found, never rolled at the table.

### Level caps by enchantment

The cap of XX applies to enchantments whose effect grows evenly with level. Enchantments that break the game at high levels stop lower:

| Enchantment | Pack maximum | Why |
| --- | --- | --- |
| Damage, speed and tool enchantments that grow evenly (Sharpness, Smite, Bane of Arthropods, Power, Efficiency, Impaling, Density, Piercing, Loyalty, Sweeping Edge, Fire Aspect and similar) | XX | Effect grows evenly; damage still meets the ceilings |
| Protection, Fire, Blast and Projectile Protection, Feather Falling | XX | Their reduction is capped at 50% anyway |
| Unbreaking | X | Durability rule (No infinites) |
| Breach | VI | Each level ignores 15% of armour; VI ignores 90%, and more would turn armour negative |
| Fortune, Looting, Luck of the Sea | V | Drop multipliers above V flood the economy |
| Lure | V | Higher levels stop fish biting |
| Quick Charge | V | Higher levels stop crossbows charging |
| Wind Burst, Riptide, Knockback, Punch | V | Launch and knockback above V break movement and PvP |
| Depth Strider, Soul Speed, Swift Sneak, Frost Walker, Respiration | V | Their effect tops out early |
| Thorns | V | Reflected damage stays a deterrent |
| Mending, Silk Touch, Infinity, Multishot, Channeling, Aqua Affinity, Flame, curses | I | Single-level by nature |
| The pack's unique enchantments | V | Found only, never rolled |
| Other mods' enchantments (Apothic, Just A Lot More Enchantments) | XX, or V for any that launch, multiply drops, reflect, or kill outright on a chance | Reviewed one by one before release |

### Where enchantment levels come from

| Source | Highest level it gives | Rule |
| --- | --- | --- |
| Enchanting table | Never more than the anvil tier of the same era: vanilla maximums in Era I, +2 in Era II, X from Era III | Apothic shelves are gated by era materials |
| Anvil | Its own tier | A book above the anvil's tier can't be applied |
| Library of Alexandria | The highest level ever inserted, up to XX | Copies still go through an anvil to reach an item |
| Chest loot, bosses, Rift Incursions | XI–XV only in Era IV–V realms and bosses; XVI–XX only in Era V–VIII realms and the Primordial line | Loot tables edited with LootJS |
| Villager trades | Vanilla maximums | Config |
| Replicator | The level of the book it copies, never higher | Copying can't raise a level |

### Anvil tiers

An anvil can only apply an enchantment up to its tier. A higher-level book is useless until the player builds a better anvil.

| Anvil | Era | Highest level it applies | Made from |
| --- | --- | --- | --- |
| Anvil | I | Vanilla maximums (Sharpness V, Protection IV) | Iron, with Easy Anvils' fairer costs |
| Reinforced Anvil | II | Vanilla maximum +2 | Steel and a Create press |
| Arcane Anvil | III | X | Source gems and an Apothic shelf core |
| Draconic Anvil | V | XV | Draconium and a dragon scale; this is the Enhanced Anvil block, renamed and recipe gated |
| Primordial Anvil | VII | XX | Primordial alloy (a pack block) |

### The Binding Ritual

Some enchantments refuse each other: Density and Breach on a mace, the four Protections, Sharpness, Smite and Bane together, Mending with Infinity. In this pack they can be bound together, at a price.

- **Where.** An Occultism pentacle around a Draconic Anvil (Era V) or a Primordial Anvil (Era VII).
- **Cost.** One realm gem, 30 XP levels and a bound spirit per binding.
- **Limit.** Each item holds at most three bindings, so a "god piece" is a deliberate build: a mace with Density and Breach, or a chestplate with all four Protections (three bindings).
- **Ceilings still apply.** All four Protections together still stop at 50% from enchantments, and armour still stops at the player's Armour Ceiling. What they add is cover against every damage type at once, not a higher number.

The Enhanced Anvil mod (NeoForge 1.21.1) does the combining: it lets an anvil join enchantments that vanilla keeps apart. Its block is the Draconic Anvil. A pack hook allows the combining only on items that have gone through the ritual, only on the Draconic or Primordial Anvil, and never above the anvil's level tier.

## Gems

Apotheosis gems are the main way to tune gear. Add-ons widen the set: Apothic Compats, Apotheosis x Iron's Spellbooks Compat (spell-school gems), Zoey's Gems for Ars Nouveau and Apothic Equipment (sockets on vanilla gear recipes).

The pack adds sixteen realm gems, one per Eye-bearing realm. Each carries the element of its realm's theme (one of the seven elements: Fire, Frost, Shock, Arcane, Void, Temporal and Sonic) and is found only in that realm. A realm gem works at full strength in its own realm and at half elsewhere. Gems obey the same ceilings as everything else; sockets cap at 3, or 4 on Mythic gear.

## Artifact gadgets

Defence and survival items sit on the artifacts (Curios) page alongside Artifacts and Relics. Each draws FE from a Gadget Battery worn on the belt. A dry battery switches every gadget off, so defence is never free and never endless.

**Slots.** The Lifeline has its own charm slot. The other gadgets go on the Gadget Belt: four slots (five for the Artificer), of which at most three may hold defence gadgets. Every activation also adds Heat to the belt's 100-point meter (pack design doc, Gadget Belt), which vents 5 points per second; at 100 the belt shuts down for 8 seconds.

### Lifeline (replaces the Totem of Undying)

The Totem of Undying is removed from the game and Charm of Undying is out of the pack. Evokers drop a Cracked Lifeline instead.

| Gadget | Era | Effect | Cost and recharge |
| --- | --- | --- | --- |
| Lifeline Charm | I | Prevents one death, leaves 2 hearts | Single use; crafted from a Cracked Lifeline |
| Phoenix Coil | III | Revive with 4 hearts and 2 s of Resistance | 2 MFE per revive; 10 min cooldown |
| Continuity Anchor | VI | Revive with half health and 3 s of immunity, clears effects | 50 MFE; 20 min cooldown |

### Defence gadgets

**Damage order.** Every hit passes through the layers in this order:

1. **Kinetic Ward** halves the fall bonus of a mace smash, if worn and charged. The mace user keeps the other half of the momentum they earned.
2. **Full nullification**: the Aegis Nullifier cancels the whole hit, as long as its damage budget for the current minute covers it. Anything above the remaining budget passes on to the next layer.
3. **Partial nullification**: the Kinetic Dampener cancels a percentage of what is left.
4. **Protection enchantments**: up to 50%.
5. **Armour and toughness** on top of Protection, up to the player's Armour Ceiling: 60% at first, 75% after a realm dragon victory, 90% only after a Primordial dragon victory (an Assisted or party win counts).

Without the Nullifier, the most anyone can block is 96%. The Nullifier can block everything, but only within its budget and only while the energy lasts.

| Gadget | Mark | Era | Effect | Limit | Cost |
| --- | --- | --- | --- | --- | --- |
| Aegis Nullifier | I | IV | Cancels whole hits | 1,000 damage per minute | 1 MFE per point (up to 1 GFE a minute) |
| Aegis Nullifier | II | VI | Cancels whole hits | 10,000 damage per minute | 1 MFE per point (up to 10 GFE a minute) |
| Aegis Nullifier | III | VIII | Cancels whole hits | 100,000 damage per minute | 1 MFE per point (up to 100 GFE a minute) |
| Kinetic Dampener | I | III | Cancels 20% of every hit | — | 50 kFE per heart cancelled |
| Kinetic Dampener | II | V | Cancels 40% of every hit | — | 50 kFE per heart cancelled |
| Kinetic Dampener | III | VII | Cancels 60% of every hit | — | 50 kFE per heart cancelled |
| Kinetic Ward | — | V | Halves the fall bonus of one mace smash | 30 s recharge | 5 MFE |
| Purifier Coil | — | III | Cancels a harmful effect as it lands | 2 s per effect type | 250 kFE per effect |
| Thermal Veil | — | IV | Cancels fire and freezing damage | — | 20 kFE per second |

**Feeding a Nullifier.** At full use a Nullifier III burns 100 GFE a minute, about two-thirds of a 40-block Stellar Tokamak's output. No belt battery holds that, so a Nullifier only runs at full strength while Flux Networks charges the player wirelessly from a big shared battery. Away from the grid it lasts as long as the belt battery does.

**Two of the same kind.** A player can wear two Nullifiers or two Dampeners, but they never stack. The strongest works first. When it is recharging or its battery runs dry, the next one takes over, and so on down the line. A Nullifier III backed by a Nullifier I covers more hits, never bigger ones.

**Worked example.** A full-height mace smash deals 3,000 damage, 2,800 of it fall bonus. The defender wears a Kinetic Ward, a Nullifier I, a Dampener III, and has a 90% Armour Ceiling. The Ward halves the fall bonus, leaving 1,600. The Nullifier cancels its full 1,000 budget, leaving 600. The Dampener cancels 60%, leaving 240. Armour stops 90%, so the defender takes 24 and survives at 200 max health. With the 60% Armour Ceiling of a player who hasn't killed a Primordial dragon, they take 96. Another smash in the same minute meets an empty Nullifier budget.

**Battery cost.** Every point a Nullifier cancels costs 1 MFE, so cancelling one 1,000-damage hit costs 1 GFE. A dry battery or a spent budget switches it off until the next minute.

**Counters.** EMP Charges (Era IV, thrown) drain 25% of every gadget battery in a 6-block radius. Axe hits drain 2% of the target's battery each. A light hit triggers the Nullifier and starts its recharge, opening a window for the heavy one. Breach lowers armour as usual.

### Utility gadgets

The utility slot holds the movement and tool gadgets (grapple, jetpack controller, Survey Drone remote and the like). The other charm and artifact items in the pack follow the same rules: every effect under the ceilings, and anything that once ran forever now draws FE.

## Prospector's Draughts

A brewed potion that shows ores of one family through stone, for a short time. Rarer ores need harder draughts:

| Draught | Era | Shows | Radius | Duration | Key ingredient |
| --- | --- | --- | --- | --- | --- |
| Common | I | Coal, copper, iron, tin | 24 blocks | 90 s | Glow berries |
| Uncommon | II | Gold, redstone, lapis, lead, silver | 20 blocks | 60 s | Amethyst shard |
| Rare | III | Diamond, emerald, osmium, uranium | 16 blocks | 45 s | A realm reagent |
| Exotic | V | Draconium, Terminite, realm minerals | 12 blocks | 30 s | Dragon scale |

Drinking one draught blocks the others for 3 minutes. The server runs Anti-Xray, so draughts are the only legal way to see ore; the server sends real blocks only within the draught's radius while the effect lasts.

## Search

Finding things should take seconds. EMI handles recipes and item search, and the storage networks have their own terminal search. Storage Finder covers loose chests: search for an item and the containers holding it glow through walls, coloured by how much is left. The Codex (X-4) and quest book have their own search.

## New pack items

Pack-made items that fill gaps between mods. All are KubeJS or datapack work.

| Item | Era | What it does |
| --- | --- | --- |
| Seismic Charge | II | Blast that reveals ores in a 9×9×9 cube as a map ping |
| Codex Lens | II | Look at any block to open its Codex and EMI entries |
| Expedition Beacon | III | Marks a realm camp; respawn point with a 30 min cooldown |
| Hazard Suits | III | One suit per realm hazard, FE-powered |
| Federation Relay | III | Gate block that links two Relay Gates across dimensions |
| Blueprint Table | III | Turns Structurize scans into MineColonies build orders |
| Field Lab | IV | Portable analysis kit for realm samples and genes |
| Chrono Anchor | V | Holds one chunk loaded for 1 hour, paid in FE |
| Resonance Tuner | V | Tunes a gem or element to a realm |
| Dragon Bond Whistle | V | Calls a bonded dragon from up to 256 blocks |
| Survey Drone | VI | Maps a 512-block area and its ores, then returns |
| Colony Ledger | II | Shows every colony's stock, needs and trade routes |
| Waystone Capacitor | I | FE buffer that powers a waystone |
| Rift Anchor | VI | Personal cross-realm return point |
| Lifeline line | I–VI | Totem replacements (see Artifact gadgets) |
| Prospector's Draughts | I–V | Ore sight by rarity (see above) |

## Client performance presets

Five presets ship as FancyMenu buttons on first launch and set Sodium, Distant Horizons, shader and Java memory options. The range runs from an 8 GB laptop to a 64 GB workstation. The memory figures are estimates for 1,378 mods; the benchmark matrix confirms them.

| Preset | For (total system RAM) | Memory to give Java | Render / simulation distance | Distant Horizons | Shaders | Turned off |
| --- | --- | --- | --- | --- | --- | --- |
| Potato | 8 GB, integrated GPU | 5 GB | 6 / 5 chunks | Off | Off | Every client-only cosmetic mod (Lite profile), animations, ambient sounds, particles; textures capped at 16× |
| Low | 16 GB, older GPU | 8 GB | 8 / 6 chunks | Off | Off | Ambient sounds, extra particles, leaf effects |
| Medium | 16–24 GB, mid-range GPU | 10 GB | 12 / 8 chunks | 32 chunks of LOD | Off | Heavy particles |
| High | 32 GB, strong GPU | 14 GB | 16 / 10 chunks | 64–128 chunks of LOD | Iris, light pack | Nothing |
| Ultra | 64 GB or more, high-end GPU | 24–32 GB | 24–32 / 12 chunks | 256–512 chunks of LOD | Iris, full pack | Nothing |

All five keep the always-on performance mods: Sodium, ImmediatelyFast, Entity Culling, FerriteCore, ModernFix, Lithium and spark for profiling. Dynamic FPS and the Sodium extras stay on test until the benchmark matrix passes them.

### Running on 8 GB

An 8 GB machine leaves about 5 GB for Java after the system and launcher. The pack gets there by cutting what the client loads, not the content:

- **Lite install profile.** The launcher offers a second profile that leaves out client-only mods: animation, sound, particle, shader, Distant Horizons, menu cosmetics and extra map overlays. Content mods stay, because a client must match the server's content.
- **ModernFix dynamic resources** loads models and textures only when needed, which is the largest single saving.
- **16× texture cap** and a smaller texture atlas on Potato.
- **Java flags:** G1GC with a 5 GB heap, string deduplication and a small young generation. ZGC is for the 24 GB-plus presets only.
- **First-run warm-up** builds the caches once, so later launches skip it.

If the Lite profile still does not fit in 5 GB during the benchmark, the fallback is to cut content mods by their memory cost. That is recorded as a gap, not assumed away.

### Large machines

On Ultra, Distant Horizons renders 256–512 chunks of distant terrain, and the larger heap keeps the LOD cache in memory. Generational ZGC keeps pauses short at that heap size. The player can raise the LOD distance further; DH generates it in the background.

### Distant Horizons on servers

Distant Horizons runs on both sides. Since version 2.3 it can generate LODs on a dedicated server and send them to players, so distant terrain arrives from the server instead of each client building it alone. The pack uses DH 3.3 for NeoForge 1.21.1 on the server and clients.

- **Pregenerate.** Chunky pregenerates each dimension's playable area before launch, so DH builds LODs from saved chunks instead of generating new ones.
- **Limit the cost.** Server LOD generation gets its own thread budget and a per-player rate limit, and stops when the server falls below 18 t/s.
- **Respect Anti-Xray.** LODs carry surface detail only; ores are never sent.
- **Clients without DH** (Potato and Low) still join normally and simply see vanilla distance.

LOD Server Support (the Voxy route) is not used: it asks clients to run Voxy instead of the Distant Horizons client, and the pack picks one LOD renderer.

## Load time

A pack this size spends most of its startup on four things: finding and transforming about 1,378 mods, building registries, baking models and stitching textures, then reloading recipes and tags when a world opens. The pack attacks each one.

| Stage | What helps | Mods and settings |
| --- | --- | --- |
| Launch to main menu | Lazy model loading, caches, balanced threads, no update checks | ModernFix (dynamic resources on), 0Pack2Reload (no resource reload when packs are unchanged), Lightload, Smooth Boot, NonUpdate Reloaded, FerriteCore, AllTheLeaks |
| Memory | Enough heap, warned when too low | Memory Settings; presets from 5 GB (Potato) to 24–32 GB (Ultra) |
| Opening a world | Fewer spawn chunks to load and fewer tag failures | Ksyxis, gamerule spawnChunkRadius 0, Load My F\*\*\*ing Tags |
| Joining a server | Large packets, long tag lists and one bad mod packet don't drop the connection | Connectivity, Network Protocol Disconnect |
| First minutes in a world | No terrain generation while playing | Chunky pregeneration on servers |
| Measuring | Startup time logged every launch | Startup Time, spark |

**Targets** (Medium preset, SSD, second launch with caches warm):

| Stage | Target |
| --- | --- |
| Launch to main menu | under 60 seconds |
| Opening a single-player world | under 40 seconds |
| Joining a pregenerated server | under 20 seconds |

These are stretch targets for 1,378 mods; big packs usually take several minutes today. Reaching them needs every lever above plus a load budget: Startup Time and spark log each launch, every mod's load cost is measured, and the slowest mods that miss the budget are cut or replaced. The first launch after install builds the caches and is allowed to be slower. KubeJS startup scripts stay small and generated data ships as a datapack, because scripts run on every launch.

## Arrival Shield

A player is never at risk while the game is still loading. From the moment they join a world or server, change dimension or respawn, until their first real input, the player is:

- **Immune:** takes no damage from any source, including the void, lava, suffocation and other players.
- **Frozen:** no gravity and no physics, so they can't fall, drown or be pushed by water, pistons or explosions.
- **Without a hitbox:** no collision; projectiles and mobs pass through.
- **Unseen:** mobs can't target them, and mobs already chasing them lose the target.
- **Inert:** hunger, temperature, radiation and status effects are paused.

The shield lifts on the first movement key, jump, attack, item use or opened container, or after 60 seconds at most, whichever comes first, after a short fade (*proposal*: 1 second) so the screen has settled. Turning the camera does not lift it. A small "Arriving" icon shows while it is on. To stop abuse, a shielded player can't pick up items, hold a chunk loaded beyond normal rules or block other players. The shield does not apply on respawn or a dimension change within 15 seconds of combat damage, the same window as the combat lock. It always applies on login, but a player who logged out within 15 s of PvP damage left a killable body behind (PvP balance), so logging out never saves anyone from a fight.

**Built as:** pack code, because no NeoForge 1.21.1 mod does this. It hooks player login, respawn and dimension change, sets the player invulnerable with no gravity and no collision, cancels mob targeting, and lifts everything when the server sees the first qualifying input or the 60-second timer ends. The implementation plan places it in the pack's companion mod.

## Mod manifest

The complete list, 1,378 mods with the purpose and role of each, lives in its own sheet: [mod manifest](https://claude.ai/artifact/FrADwvwtgKECNU2RjmQ1Xr).

- **1,378 mods, all on by default:** 192 core, 981 included, 71 performance mods on test and 134 libraries.
- **Every row** gives the mod's purpose and role, area, era, side, source, the checked NeoForge 1.21.1 build and its download count.
- **Excluded tab:** 612 mods that were checked and left out, each with its reason.
- **Reserve tab:** 219 checked mods ready to fill a gap.
- **Gaps tab:** the status table summarised below.
- **Latest reviews:** on 12 December, about 140 mods from ATM10, More Flux Storage, load-time mods (Lightload, Smooth Boot, NonUpdate Reloaded, 0Pack2Reload, Connectivity, Network Protocol Disconnect), server anti-xray, Areas for named colony districts, and small quality-of-life, building and food mods. On 13 December, a dependency audit of every NeoForge 1.21.1 build: six missing required libraries added (CB Multipart, Voltaic, Refined Storage – Quartz Arsenal, Forgified Fabric API, Framework, Bad Packets), PvP Flag added for opt-in PvP, nine conflicting mods removed (Monocle, TooManyRecipeViewers, Steve's Realistic Sleep, Seamless Sleep, Immersive Snow, Better Mods Button, (Sodium) Chloride, Colorwheel, Colorwheel Patcher), and 24 client/server flags corrected.

## Removed mods and why

There is no optional tier. Every mod that fits with the rest is now on by default, and the client presets decide which cosmetic mods a weak PC switches off. The pack has 1,378 mods, all on by default. 32 mods were removed because they clash with or duplicate another mod (nine of them in the 13 December dependency audit); the Excluded tab lists each one with its reason.

| Removed | Why |
| --- | --- |
| Epic Fight and 3 compat mods | Clashes with Better Combat, the one combat system |
| Dynamic Trees and 3 add-ons | Covers only some of the pack's trees, breaks tree farms, costs performance |
| Blood Magic (unofficial port) | Alpha port that duplicates Neo Vitae |
| Ocean's Descent | A second Abyss realm beside Abyssal Planet, with no confirmed 1.21.1 file |
| Colonies at War | War 'N Taxes and War 'n Nobility already run colony wars |
| DisguiseHeads | Lets players impersonate others; no role |
| Punchy!, Hold My Items | Their first-person animations fight Better Combat's |
| Falling Leaves, Ambient Environment, ExtraSounds Next, Satisfying Buttons, Tiny Item Animations, Immersive UI | Each duplicates a mod already in (Particular, AmbientSounds, Sounds, Smooth Swapping, Smooth Gui) |
| Better Foliage Renewed, Physics Mod | Heavy, and Better Foliage clashes with leaf culling |

Now on by default: Ad Astra and its add-on, Immersive Aircraft, Simple Voice Chat, War 'N Taxes and War 'n Nobility (wars follow the server's PvP rules), Iris and Distant Horizons (set by the presets), and the remaining client visuals and sounds. Athena and Fusion are now listed as required libraries. The alloy route that used Modern Industrialization's blast furnace now uses Immersive Engineering's Arc Furnace at 512 FE/t.

## Status and gaps

This replaces the earlier pass-by-pass gap analyses. Of 32 gaps tracked, 11 are closed, 15 are reduced, none is open and 6 are new. The Gaps tab of the mod manifest has the full wording.

| Gap | Status | Next step |
| --- | --- | --- |
| Pack systems with no mod behind them | Reduced | Prototype the tokamak in Custom Machinery; Java only for the dragon, the Perfect roll, charters and Wards |
| Era VII–VIII content | Reduced | Write the Era VII–VIII recipe tree in KubeJS, one singularity per realm mineral |
| Realm support is uneven | Reduced | Build the realm kits as data packs, one realm at a time |
| Unverified core mods | Reduced | Confirm the last 16 CurseForge-only files at lockfile time |
| Story and NPCs | Reduced | Write the dialogue and quest text |
| Discipline support | Reduced | Write the Pufferfish's Skills tree files |
| Two spell systems | Reduced | Write and test the KubeJS spell-power cap |
| Performance budget | Reduced | Run the benchmark with every cosmetic mod on, then set the Low preset |
| Too much of some things | Reduced | First clutter audit after the playtest |
| Accessibility | Reduced | Colour-blind and reduced-motion notes in the presets |
| Mount progression | Reduced | Balance dragon flight against elytra and jetpacks |
| GregTech on 1.21.1 | New | Test first; the first mod to drop if it fails |
| Engines need tuning | New | Keep every engine config in the pack repo; run the Clock test |
| Beta-channel engines | New | Pin versions and keep a fallback for each |
| Magic depth, combat mechanics, ranged progression, currencies, weather, mid-late bosses, combat profiles, energy units | Closed | Check the closed items in the first playtest |
| Startup and join time | Reduced | Measure every preset against the load-time targets; pregenerate server worlds |
| Survival needs | New | Decide whether to add a thirst system (Thirst Was Taken) |
| ATM10 parity, shared energy storage | Closed | Recheck when ATM10 updates |

**Next, in order:**

1. Build the tokamak as a Custom Machinery prototype; the collider and linac copy its route.
2. Write the single-unit configs and the language pack (EU, OP and µI shown as FE), then test GregTech.
3. Confirm the last 16 CurseForge-only files and cut the lockfile.
4. Write the Era VII–VIII recipe tree and the realm minerals in KubeJS.
5. Ship the realm kits, starting with Undergarden and Bumblezone.
6. Run the benchmark matrix and finalise the client presets.

## Research log

These are the mod facts checked and what each changed in the design. Checked December 2026 on release pages and mod documentation.

| Fact | Effect on the design |
| --- | --- |
| Create 6 on 1.21.1 added packagers, frogports, postboxes, stock tickers, redstone requesters and train package delivery ([Create 6.0.0](https://modrinth.com/mod/create/version/NEb0yK69)) | Supply contracts with the colony (II-4) |
| Mekanism's SPS is the only antimatter source, capped at 2 mB/t; a pellet needs 1,000 mB ([SPS guide](https://www.minecraft-guides.com/mod/mekanism/wiki/supercritical-phase-shifter/), [Mekanism wiki](https://wiki.aidancbrady.com/wiki/SPS)) | Concordium's industrial proof (V-4) |
| Apotheosis 9 has World Tiers that scale loot and enemies, and Invaders from the Frontier tier ([Apotheosis](https://modrinth.com/project/rqFWfVlz), [overview](https://www.modpackindex.com/mod/7023/apotheosis)) | World Tier mapping (X-1); elites use Apothic Elites (I-6) |
| Apothic Enchanting's block stats are datapack-configurable ([Apothic Enchanting](https://modrinth.com/project/apothic-enchanting)) | Dusk plating as an enchanting power source |
| MineColonies crafter recipes take a crafter and min/max building levels ([MineColonies recipes](https://minecolonies.com/wiki/tutorials/datapacks/recipes)) | Colony Seal (V-5), Expedition Kits (III-6), biotech (VII-4) |
| Mystical Agriculture infusion recipes: one altar item, up to eight pedestal items ([infusion recipes](https://blakesmods.com/docs/1.19/mysticalagriculture/infusion-recipes)) | Evolved Ghast Tear (V-6) |
| Draconic Evolution 3.1.4 exists for 1.21.1 NeoForge, labelled beta ([Modrinth](https://modrinth.com/project/nBqivi8H/version/lBMsiWyw)) | Primordial fusion; pin and test early |
| Deeper and Darker 1.4 (1.21.1) overhauled the Otherside; it has a `dampens_vibrations` armour tag ([1.4 file](https://www.curseforge.com/minecraft/mc-mods/deeperdarker/files/7940538), [changelog](https://modrinth.com/project/fnAffV0n/version/tqPSIRGd)) | Stealth tools (III-8) |
| PneumaticCraft 8.2.21: drone dimension conditions; Pneumatic Armour hacks sculk sensors ([release](https://modrinth.com/mod/pneumaticcraft-repressurized/version/JKqGh7uZ)) | Drones (III-7), Engineer stealth (III-8) |
| Cataclysm bosses cap per-hit damage, punish ranged camping and can disable flight ([guide](https://craftdownunder.co/guides/mods/lenders-cataclysm)); 1.21.1 builds exist ([3.15](https://www.curseforge.com/minecraft/mc-mods/lendercataclysm/files/6849033)) | Arena warnings for Skyknights (III-9) |
| Iron's Spells is at 3.15.x for 1.21.1, with a large addon ecosystem ([3.15.6](https://www.curseforge.com/minecraft/mc-mods/irons-spells-n-spellbooks/files/7907341)) | Arcanist lane; add-ons now in the manifest |
| Ars Nouveau 5.11.x and Ars Elemental exist for 1.21.1 ([Ars Nouveau](https://www.curseforge.com/minecraft/mc-mods/ars-nouveau/files/7634236), [Ars Elemental](https://www.curseforge.com/minecraft/mc-mods/ars-elemental/files/7619550)) | Source ↔ FE bridge (rules) |
| Botania on 1.21.1 exists only as the unofficial "Botania Revived" port ([Botania Revived](https://www.curseforge.com/minecraft/mc-mods/botania-revived)) | Botania Revived is in the pack |
| No official Tinkers' Construct for 1.21.1; only unofficial ports ([Neo Tinkers'](https://moddex.gg/mod/neotinkers)) | Silent Gear stays the tool system |
| Ice and Fire on 1.21.1 is an unofficial port ([port](https://www.curseforge.com/minecraft/mc-mods/ice-and-fire-dragons-port/files/8079898)) | Not in the core: it would compete with the Primordial dragons |
| Better Combat for NeoForge 1.21.1 is labelled beta; Epic Fight also exists ([Better Combat](https://modrinth.com/mod/better-combat/version/2.1.2+1.21.1-neoforge), [Epic Fight compat](https://www.curseforge.com/minecraft/mc-mods/epic-fight-weapons-compat)) | Better Combat is the one combat system; Epic Fight was removed |
| Occultism 1.21.1 and a Create integration exist ([Occultism](https://modrinth.com/mod/occultism/version/1.21.1-neoforge-1.215.0), [Occult Engineering](https://www.curseforge.com/minecraft/mc-mods/create-occult-engineering/files/7993524)) | Spirit workers for the Steward lane (II-10) |

**Mod-list corrections from this research:** Tinkers' Construct stays out; Botania (as Botania Revived) and Ice and Fire (Community Edition) are in; Storage Drawers stays beside Functional Storage, since the two have different focuses.

## Sources and open checks

The in-game audits were replaced by web research (December 2026). Sources used, in addition to the research log above:

| Topic | Source |
| --- | --- |
| Arcana, Iceika, Vethea, Divine Twilight and Mortum bosses, portals and mobs | DivineRPG wiki (divine-rpg.fandom.com) and DivineRPG release notes for 1.10.x |
| Voidscape Voidic damage, augmented Null Servants, Paranoia | Voidscape wiki and mod page |
| Undergarden biomes, Forgotten Guardian, Stoneborn, Catacombs | The Undergarden wiki and mod guides |
| Sempiternal Sanctum and Cosmic Crystal | The Bumblezone changelogs |
| Kraken and Abyssal Serpent | Abyssal Planet mod page (1.21.1 NeoForge) |
| Koa towns, Ashen tribe | Tropicraft wiki |
| SPS rate and antimatter cost | Mekanism wiki |
| Infusion Altar and pedestals | Mystical Agriculture wiki |
| Crafter recipe building levels | MineColonies wiki (recipe datapack format) |
| Drone dimension condition, Pneumatic Armour hacks | PneumaticCraft: Repressurized changelog and manual |
| World Tiers, Apothic Enchanting stats | Apotheosis 1.21.1 changelog and wiki |
| Cataclysm boss rules | L\_Ender's Cataclysm changelog (1.21.1) |

### Still open

- **Gadget count:** the gadget section specifies the 10 core gadgets. The other 7 from the combat design follow the same rule (Mk I native recipe, Mk II crystal upgrade) and get numbers at the first combat playtest.
- **Items marked *verify*:** checked against the pinned builds when the lockfile is cut, since mod versions change between now and release.
- **All numbers marked *proposal*:** first tuned on the test server, then on the closed playtest.
