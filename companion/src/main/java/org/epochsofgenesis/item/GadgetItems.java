package org.epochsofgenesis.item;

import net.minecraft.world.item.Item;
import net.minecraft.world.item.Rarity;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/**
 * Defence gadget items (GAD-005): Aegis Nullifier I-III, Kinetic Dampener I-III, Kinetic Ward.
 * Registered in the project's {@code cdg} namespace. Their behaviour lives in the pure combat models
 * and the damage event; these items only mark what a player carries. Era gating, FE storage, Curios
 * belt slots and textures are not built yet.
 */
public final class GadgetItems {
    public static final DeferredRegister.Items ITEMS = DeferredRegister.createItems("cdg");

    /** Ingot of the Primordial tier (ANV-001); no production route is defined yet, so it is obtainable only by command. */
    public static final java.util.List<DeferredItem<RealmGemItem>> REALM_GEMS = RealmGems.register(ITEMS);
    public static final DeferredItem<Item> PRIMORDIAL_ALLOY = gadget("primordial_alloy", Rarity.EPIC);
    public static final DeferredItem<Item> AEGIS_NULLIFIER_1 = gadget("aegis_nullifier_1", Rarity.UNCOMMON);
    public static final DeferredItem<Item> AEGIS_NULLIFIER_2 = gadget("aegis_nullifier_2", Rarity.RARE);
    public static final DeferredItem<Item> AEGIS_NULLIFIER_3 = gadget("aegis_nullifier_3", Rarity.EPIC);
    public static final DeferredItem<Item> KINETIC_DAMPENER_1 = gadget("kinetic_dampener_1", Rarity.UNCOMMON);
    public static final DeferredItem<Item> KINETIC_DAMPENER_2 = gadget("kinetic_dampener_2", Rarity.RARE);
    public static final DeferredItem<Item> KINETIC_DAMPENER_3 = gadget("kinetic_dampener_3", Rarity.EPIC);
    public static final DeferredItem<Item> KINETIC_WARD = gadget("kinetic_ward", Rarity.RARE);

    /** Dropped by Evokers in place of the Totem of Undying (LIF-001). Crafting uses are not defined yet. */
    public static final DeferredItem<Item> CRACKED_LIFELINE = gadget("cracked_lifeline", Rarity.UNCOMMON);
    public static final DeferredItem<Item> EMP_CHARGE = ITEMS.register("emp_charge",
            () -> new EmpChargeItem(new Item.Properties().stacksTo(16).rarity(Rarity.UNCOMMON)));
    public static final DeferredItem<Item> PHOENIX_COIL = gadget("phoenix_coil", Rarity.RARE);
    public static final DeferredItem<Item> CONTINUITY_ANCHOR = gadget("continuity_anchor", Rarity.EPIC);
    public static final DeferredItem<Item> LIFELINE_CHARM = gadget("lifeline_charm", Rarity.UNCOMMON);

    /** Made by an Occultism ritual (ANV-002); used on a Draconic or better anvil it gives an item one binding credit. */
    public static final DeferredItem<Item> BINDING_CHARTER = gadget("binding_charter", Rarity.EPIC);

    /** Reveals ores in a 9x9x9 cube (ITM-001, Era II). */
    public static final DeferredItem<Item> SEISMIC_CHARGE = ITEMS.register("seismic_charge",
            () -> new SeismicChargeItem(new Item.Properties().stacksTo(16).rarity(Rarity.UNCOMMON)));

    /** Analyses the sample in the other hand: provenance and realm gem data (ITM-001, Era IV, AD-064). */
    public static final DeferredItem<Item> FIELD_LAB = ITEMS.register("field_lab",
            () -> new FieldLabItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Names a block, its source mod and tags (ITM-001, Era II, AD-065). */
    public static final DeferredItem<Item> CODEX_LENS = ITEMS.register("codex_lens",
            () -> new CodexLensItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Lists the user's MineColonies colonies (ITM-001, Era II, AD-062). */
    public static final DeferredItem<Item> COLONY_LEDGER = ITEMS.register("colony_ledger",
            () -> new ColonyLedgerItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Reports ores across a 512-block area of loaded chunks (ITM-001, Era VI, AD-060). */
    public static final DeferredItem<Item> SURVEY_DRONE = ITEMS.register("survey_drone",
            () -> new SurveyDroneItem(new Item.Properties().stacksTo(1).rarity(Rarity.RARE)));

    /** Tunes a realm gem to the realm the player stands in (ITM-001, Era V). */
    public static final DeferredItem<Item> RESONANCE_TUNER = ITEMS.register("resonance_tuner",
            () -> new ResonanceTunerItem(new Item.Properties().stacksTo(1).rarity(Rarity.RARE)));

    /** Removes harmful effects, 3 charges (GAD-006). */
    public static final DeferredItem<Item> CLEANSE_INJECTOR = ITEMS.register("cleanse_injector",
            () -> new CleanseInjectorItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Knocks back mobs within 5 blocks (GAD-006). */
    public static final DeferredItem<Item> REPULSOR_PULSE = ITEMS.register("repulsor_pulse",
            () -> new RepulsorPulseItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Speed and Haste for the user and allies (GAD-006). */
    public static final DeferredItem<Item> STIM_PROJECTOR = ITEMS.register("stim_projector",
            () -> new StimProjectorItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Strips one beneficial effect from a target (GAD-006). */
    public static final DeferredItem<Item> DISRUPTOR = ITEMS.register("disruptor",
            () -> new DisruptorItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Short teleport along the view (GAD-006). */
    public static final DeferredItem<Item> BLINK_MODULE = ITEMS.register("blink_module",
            () -> new BlinkModuleItem(new Item.Properties().stacksTo(1).rarity(Rarity.RARE)));

    /** Pulls you to a block or a light mob to you (GAD-006). */
    public static final DeferredItem<Item> GRAPPLE_COIL = ITEMS.register("grapple_coil",
            () -> new GrappleCoilItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Reports biome and structures here (GAD-006). */
    public static final DeferredItem<Item> SURVEY_SCANNER = ITEMS.register("survey_scanner",
            () -> new SurveyScannerItem(new Item.Properties().stacksTo(1)));

    /** Drags a flying target to the ground (GAD-006). */
    public static final DeferredItem<Item> GRAVITY_SNARE = ITEMS.register("gravity_snare",
            () -> new GravitySnareItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Returns you to your last safe spot from a void fall or near death (GAD-006). */
    public static final DeferredItem<Item> VOID_TETHER = ITEMS.register("void_tether",
            () -> new VoidTetherItem(new Item.Properties().stacksTo(1).rarity(Rarity.EPIC)));

    /** Knockback immunity, no jumping (GAD-006). */
    public static final DeferredItem<Item> GRAV_ANCHOR = ITEMS.register("grav_anchor",
            () -> new GravAnchorItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Water breathing (GAD-006). */
    public static final DeferredItem<Item> PRESSURE_SEAL = ITEMS.register("pressure_seal",
            () -> new PressureSealItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** No vibrations while on (GAD-006). */
    public static final DeferredItem<Item> ECHO_DAMPER = ITEMS.register("echo_damper",
            () -> new EchoDamperItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Heals an allied player in sight (GAD-006). */
    public static final DeferredItem<Item> MEDI_BEAM = ITEMS.register("medi_beam",
            () -> new MediBeamItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    /** Counters the Heat hazard meter (GAD-006). */
    public static final DeferredItem<Item> THERMAL_REGULATOR = ITEMS.register("thermal_regulator",
            () -> new ThermalRegulatorItem(new Item.Properties().stacksTo(1).rarity(Rarity.UNCOMMON)));

    public static final DeferredItem<Item> ACCORD_SIGIL = ITEMS.register("accord_sigil",
            () -> new AccordSigilItem(new Item.Properties().stacksTo(16).rarity(Rarity.RARE)));

    /** Prospector's Draughts (DRA-001), one per tier. */
    public static final DeferredItem<Item> DRAUGHT_COMMON = draught("prospectors_draught_common", ProspectorDraught.Tier.COMMON, Rarity.COMMON);
    public static final DeferredItem<Item> DRAUGHT_UNCOMMON = draught("prospectors_draught_uncommon", ProspectorDraught.Tier.UNCOMMON, Rarity.UNCOMMON);
    public static final DeferredItem<Item> DRAUGHT_RARE = draught("prospectors_draught_rare", ProspectorDraught.Tier.RARE, Rarity.RARE);
    public static final DeferredItem<Item> DRAUGHT_EXOTIC = draught("prospectors_draught_exotic", ProspectorDraught.Tier.EXOTIC, Rarity.EPIC);

    /** Stillglass Vial (AD-057): ten minutes of Temporal drift protection. */
    public static final DeferredItem<Item> STILLGLASS_VIAL = ITEMS.register("stillglass_vial",
            () -> new StillglassVialItem(new Item.Properties().stacksTo(16).rarity(Rarity.UNCOMMON)));

    private GadgetItems() {}

    private static DeferredItem<Item> gadget(String name, Rarity rarity) {
        return ITEMS.registerSimpleItem(name, new Item.Properties().stacksTo(1).rarity(rarity));
    }

    private static DeferredItem<Item> draught(String name, ProspectorDraught.Tier tier, Rarity rarity) {
        return ITEMS.register(name, () -> new ProspectorDraughtItem(tier, new Item.Properties().stacksTo(16).rarity(rarity)));
    }

    public static void register(IEventBus modBus) {
        ITEMS.register(modBus);
    }

    /** Tier of an Aegis Nullifier item, 0 when the item is not one. */
    public static int nullifierTier(Item item) {
        if (item == AEGIS_NULLIFIER_3.get()) {
            return 3;
        }
        if (item == AEGIS_NULLIFIER_2.get()) {
            return 2;
        }
        return item == AEGIS_NULLIFIER_1.get() ? 1 : 0;
    }

    /** Tier of a Kinetic Dampener item, 0 when the item is not one. */
    public static int dampenerTier(Item item) {
        if (item == KINETIC_DAMPENER_3.get()) {
            return 3;
        }
        if (item == KINETIC_DAMPENER_2.get()) {
            return 2;
        }
        return item == KINETIC_DAMPENER_1.get() ? 1 : 0;
    }

    /** Lifeline tier of an item (LIF-002), 0 when it is not a Lifeline. */
    public static int lifelineTier(Item item) {
        if (item == CONTINUITY_ANCHOR.get()) {
            return org.epochsofgenesis.combat.LifelineRules.CONTINUITY_ANCHOR;
        }
        if (item == PHOENIX_COIL.get()) {
            return org.epochsofgenesis.combat.LifelineRules.PHOENIX_COIL;
        }
        return item == LIFELINE_CHARM.get() ? org.epochsofgenesis.combat.LifelineRules.CHARM : 0;
    }

    public static boolean isWard(Item item) {
        return item == KINETIC_WARD.get();
    }
}
