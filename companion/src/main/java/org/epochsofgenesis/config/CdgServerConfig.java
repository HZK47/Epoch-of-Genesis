package org.epochsofgenesis.config;

import net.neoforged.neoforge.common.ModConfigSpec;
import org.epochsofgenesis.combat.CombatCaps;
import org.epochsofgenesis.combat.ExposureRules;
import org.epochsofgenesis.combat.SpeedCaps;
import org.epochsofgenesis.travel.CombatLock;
import org.epochsofgenesis.travel.RelayGateRules;
import org.epochsofgenesis.travel.RiftAnchorRules;
import org.epochsofgenesis.travel.WaystoneTravelRules;

/**
 * Adapter exposing pack balance numbers as {@code config/cdg-server.toml} (PKG-011). Defaults come
 * from the pure domain records so there is one source of truth; the domain records re-validate
 * values when a snapshot is taken.
 */
public final class CdgServerConfig {
    public static final ModConfigSpec SPEC;
    private static final CdgServerConfig INSTANCE;

    static {
        ModConfigSpec.Builder b = new ModConfigSpec.Builder();
        INSTANCE = new CdgServerConfig(b);
        SPEC = b.build();
    }

    private final ModConfigSpec.IntValue baseCooldown, secondsPerTenBlocks, freeRadius, dimensionPenalty;
    private final ModConfigSpec.LongValue feePerBlock, capacitorCapacity;
    private final ModConfigSpec.DoubleValue xpPerBlock;
    private final ModConfigSpec.DoubleValue maxDamage, maxProtection, maxBlock, maxHealth, healFraction;
    private final ModConfigSpec.DoubleValue glidingProjectileBonus, walkMultiplier, flightMultiplier;
    private final ModConfigSpec.LongValue relayFePerBlock, riftFee, riftCooldownTicks;
    private final ModConfigSpec.IntValue riftAnchors;
    private final ModConfigSpec.IntValue spawnerFe, spawnerRadius, upkeepFe;
    private final ModConfigSpec.ConfigValue<java.util.List<? extends String>> bossArenas;
    private final ModConfigSpec.IntValue relayDimensionMultiplier, relayCooldown, relayDimensionPenalty;
    private final ModConfigSpec.IntValue lockSeconds, maxFreeTeleport, mobilityMax, mobilityCooldown;

    private CdgServerConfig(ModConfigSpec.Builder b) {
        WaystoneTravelRules.Config w = WaystoneTravelRules.Config.DEFAULTS;
        CombatLock.Config c = CombatLock.Config.DEFAULTS;
        CombatCaps.Config k = CombatCaps.Config.DEFAULTS;
        b.push("waystones");
        baseCooldown = b.defineInRange("baseCooldownSeconds", w.baseCooldownSeconds(), 0, 86_400);
        secondsPerTenBlocks = b.defineInRange("secondsPerTenBlocks", w.secondsPerTenBlocks(), 0, 3_600);
        freeRadius = b.defineInRange("freeRadiusBlocks", w.freeRadiusBlocks(), 0, 30_000_000);
        dimensionPenalty = b.defineInRange("dimensionPenaltySeconds", w.dimensionPenaltySeconds(), 0, 86_400);
        feePerBlock = b.defineInRange("feePerBlock", w.feePerBlock(), 0L, 1_000_000_000L);
        xpPerBlock = b.defineInRange("xpPointsPerBlock", w.xpPointsPerBlock(), 0.0D, 1_000.0D);
        capacitorCapacity = b.defineInRange("capacitorCapacityFe", w.capacitorCapacityFe(), 0L, Long.MAX_VALUE / 4);
        b.pop();
        RelayGateRules.Config r = RelayGateRules.Config.DEFAULTS;
        b.push("relay_gate");
        relayFePerBlock = b.defineInRange("fePerBlock", r.fePerBlock(), 0L, 1_000_000_000L);
        relayDimensionMultiplier = b.defineInRange("crossDimensionMultiplier", r.crossDimensionMultiplier(), 1, 1_000);
        relayCooldown = b.defineInRange("baseCooldownSeconds", r.baseCooldownSeconds(), 0, 86_400);
        relayDimensionPenalty = b.defineInRange("dimensionPenaltySeconds", r.dimensionPenaltySeconds(), 0, 86_400);
        b.pop();
        RiftAnchorRules.Config ra = RiftAnchorRules.Config.DEFAULTS;
        b.push("rift_anchor");
        riftFee = b.defineInRange("feePerJump", ra.feePerJump(), 0L, 2_000_000_000L);
        riftCooldownTicks = b.defineInRange("cooldownTicks", ra.cooldownTicks(), 0L, 100_000_000L);
        riftAnchors = b.defineInRange("maxAnchorsPerPlayer", ra.maxAnchorsPerPlayer(), 1, 16);
        b.pop();
        b.push("spawner");
        spawnerFe = b.comment("FE a spawner block pays per spawn from an energy block nearby; 0 disables (CAP-012)")
                .defineInRange("fePerSpawn", 500, 0, 1_000_000);
        spawnerRadius = b.comment("Blocks around the spawn searched for an energy block")
                .defineInRange("searchRadius", 4, 1, 8);
        b.pop();
        b.push("upkeep");
        upkeepFe = b.comment("FE a damageable item with its own energy storage pays per block broken to avoid the wear; 0 disables (CAP-009)")
                .defineInRange("fePerUse", 50, 0, 1_000_000);
        b.pop();
        b.push("bossArenas");
        bossArenas = b.comment("BOS-004 story-boss arenas: id|dimension|minX,minY,minZ|maxX,maxY,maxZ|entranceX,entranceY,entranceZ. "
                + "A player who would die inside one returns to the entrance with their gear and the hostile mobs inside are cleared.")
                .defineListAllowEmpty("arenas", java.util.List.of(), () -> "", o -> o instanceof String);
        b.pop();
        b.push("caps");
        maxDamage = b.defineInRange("maxDamagePerHit", k.maxDamagePerHit(), 1.0D, 1.0E12D);
        maxProtection = b.defineInRange("maxProtection", k.maxProtection(), 0.0D, 1.0D);
        maxBlock = b.defineInRange("maxBlockWithoutNullifier", k.maxBlockWithoutNullifier(), 0.0D, 1.0D);
        maxHealth = b.defineInRange("maxHealth", k.maxHealth(), 1.0D, 1_000_000.0D);
        healFraction = b.defineInRange("maxHealPerSecondFraction", k.maxHealPerSecondFraction(), 0.0D, 1.0D);
        b.pop();
        b.push("exposure");
        glidingProjectileBonus = b.defineInRange("glidingProjectileBonus",
                ExposureRules.Config.DEFAULTS.glidingProjectileBonus(), 0.0D, 10.0D);
        b.pop();
        b.push("speed");
        walkMultiplier = b.defineInRange("walkMultiplier", SpeedCaps.Config.DEFAULTS.walkMultiplier(), 1.0D, 100.0D);
        flightMultiplier = b.defineInRange("flightMultiplier", SpeedCaps.Config.DEFAULTS.flightMultiplier(), 1.0D, 100.0D);
        b.pop();
        b.push("combatLock");
        lockSeconds = b.defineInRange("lockSeconds", c.lockSeconds(), 0, 3_600);
        maxFreeTeleport = b.defineInRange("maxFreeTeleportBlocks", c.maxFreeTeleportBlocks(), 0, 30_000_000);
        mobilityMax = b.defineInRange("mobilityMaxBlocks", c.mobilityMaxBlocks(), 0, 30_000_000);
        mobilityCooldown = b.defineInRange("mobilityCooldownSeconds", c.mobilityCooldownSeconds(), 0, 3_600);
        b.pop();
    }

    public static CdgServerConfig get() {
        return INSTANCE;
    }

    /** Current waystone settings; only valid after the server config has loaded. */
    public WaystoneTravelRules.Config waystoneConfig() {
        return new WaystoneTravelRules.Config(baseCooldown.get(), secondsPerTenBlocks.get(), freeRadius.get(),
                dimensionPenalty.get(), feePerBlock.get(), xpPerBlock.get(), capacitorCapacity.get());
    }

    /** Current Relay Gate settings; only valid after the server config has loaded. */
    public RelayGateRules.Config relayConfig() {
        return new RelayGateRules.Config(relayFePerBlock.get(), relayDimensionMultiplier.get(), relayCooldown.get(),
                relayDimensionPenalty.get());
    }

    /** Current Rift Anchor settings; only valid after the server config has loaded. */
    public RiftAnchorRules.Config riftConfig() {
        return new RiftAnchorRules.Config(riftFee.get(), riftCooldownTicks.get(), riftAnchors.get());
    }

    /** Current combat lock settings; throws IllegalArgumentException if the cross-field rule is violated. */
    public CombatLock.Config combatLockConfig() {
        return new CombatLock.Config(lockSeconds.get(), maxFreeTeleport.get(), mobilityMax.get(),
                mobilityCooldown.get());
    }

    /** Current combat caps; only valid after the server config has loaded. */
    public CombatCaps.Config combatCapsConfig() {
        return new CombatCaps.Config(maxDamage.get(), maxProtection.get(), maxBlock.get(), maxHealth.get(),
                healFraction.get());
    }

    /** FE per spawner-block spawn (CAP-012). */
    public int spawnerFe() {
        return spawnerFe.get();
    }

    /** Configured story-boss arenas (BOS-004). */
    public java.util.List<? extends String> bossArenas() {
        return bossArenas.get();
    }

    /** FE per use that keeps a powered tool from wearing (CAP-009). */
    public int upkeepFe() {
        return upkeepFe.get();
    }

    /** Search radius around a spawner-block spawn for a payer (CAP-012). */
    public int spawnerSearchRadius() {
        return spawnerRadius.get();
    }

    /** Current speed ceilings (CAP-008); only valid after the server config has loaded. */
    public SpeedCaps.Config speedConfig() {
        return new SpeedCaps.Config(walkMultiplier.get(), flightMultiplier.get());
    }

    /** Current exposure settings (PVP-006); only valid after the server config has loaded. */
    public ExposureRules.Config exposureConfig() {
        return new ExposureRules.Config(glidingProjectileBonus.get());
    }
}
