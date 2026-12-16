package org.epochsofgenesis.gametest;

import java.util.function.Consumer;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.level.GameType;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.CombatCaps;
import org.epochsofgenesis.config.CdgServerConfig;
import org.epochsofgenesis.events.CdgGameplayEvents;
import org.epochsofgenesis.travel.CombatLock;
import org.epochsofgenesis.travel.WaystoneTravelRules;

/**
 * Runtime smoke tests, active only when the {@code cdg} GameTest namespace is enabled (the Gradle
 * {@code runGameTestServer} task). They check that the server config loaded with the documented
 * defaults and that the gameplay event handlers were initialised on server start.
 */
@GameTestHolder(CdgCore.RESOURCE_NAMESPACE)
@PrefixGameTestTemplate(false)
public final class CdgRuntimeGameTests {
    private CdgRuntimeGameTests() {}

    @GameTest(template = "empty")
    public static void serverConfigLoadsDocumentedDefaults(GameTestHelper helper) {
        CdgServerConfig config = CdgServerConfig.get();
        helper.assertTrue(config.waystoneConfig().equals(WaystoneTravelRules.Config.DEFAULTS),
                "waystone config differs from defaults: " + config.waystoneConfig());
        helper.assertTrue(config.combatLockConfig().equals(CombatLock.Config.DEFAULTS),
                "combat lock config differs from defaults: " + config.combatLockConfig());
        helper.assertTrue(config.combatCapsConfig().equals(CombatCaps.Config.DEFAULTS),
                "combat caps config differs from defaults: " + config.combatCapsConfig());
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void gameplayHandlersAreActiveAfterServerStart(GameTestHelper helper) {
        helper.assertTrue(CdgGameplayEvents.isActive(), "gameplay handlers were not initialised on server start");
        helper.succeed();
    }

    /** Mock server player in survival mode; discarded by {@link #release}. */
    @SuppressWarnings("removal")
    private static ServerPlayer survivalPlayer(GameTestHelper helper) {
        ServerPlayer player = helper.makeMockServerPlayerInLevel();
        player.setGameMode(GameType.SURVIVAL);
        player.setHealth(player.getMaxHealth());
        return player;
    }

    private static void release(GameTestHelper helper, ServerPlayer player) {
        helper.getLevel().getServer().getPlayerList().remove(player);
    }

    /** Vanilla gives new server players 60 ticks of spawn invulnerability; damage tests wait it out. */
    private static final int SPAWN_PROTECTION_WAIT_TICKS = 65;
    private static final int DAMAGE_TEST_TIMEOUT_TICKS = 200;

    /** Runs {@code body} once spawn protection has ended, then succeeds the test. */
    private static void afterSpawnProtection(GameTestHelper helper, Runnable body) {
        helper.runAfterDelay(SPAWN_PROTECTION_WAIT_TICKS, () -> {
            body.run();
            helper.succeed();
        });
    }

    /** Runs {@code action} while recording the damage the pipeline reports after reductions. */
    private static float damageAfterReductions(Runnable action) {
        float[] seen = {-1.0F};
        Consumer<LivingDamageEvent.Pre> listener = event -> seen[0] = event.getNewDamage();
        NeoForge.EVENT_BUS.addListener(listener);
        try {
            action.run();
        } finally {
            NeoForge.EVENT_BUS.unregister(listener);
        }
        return seen[0];
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void damageIsClampedAtTenMillion(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        afterSpawnProtection(helper, () -> {
            float landed = damageAfterReductions(() -> victim.hurt(helper.getLevel().damageSources().generic(), 20_000_000F));
            release(helper, victim);
            helper.assertTrue(landed == 10_000_000F, "expected 1.0E7 after clamp, saw " + landed);
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void armourIsStoppedAtSixtyPercentCeiling(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        victim.getAttribute(Attributes.ARMOR).setBaseValue(20.0D);
        victim.getAttribute(Attributes.ARMOR_TOUGHNESS).setBaseValue(12.0D);
        afterSpawnProtection(helper, () -> {
            // Cactus damage is reduced by armour; the generic type bypasses it in vanilla.
            float landed = damageAfterReductions(() -> victim.hurt(helper.getLevel().damageSources().cactus(), 10F));
            release(helper, victim);
            // Vanilla armour 20 / toughness 12 would stop 72% of 10 (2.8 left); the base ceiling leaves 4.0.
            helper.assertTrue(Math.abs(landed - 4.0F) < 0.001F, "expected 4.0 after 60% ceiling, saw " + landed);
        });
    }

    @GameTest(template = "empty")
    public static void healBudgetLimitsStackedHealing(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        player.setHealth(1.0F);
        player.heal(10.0F);
        float afterFirst = player.getHealth();
        player.heal(10.0F);
        float afterSecond = player.getHealth();
        release(helper, player);
        // Budget is 20% of 20 max health = 4 per second.
        helper.assertTrue(Math.abs(afterFirst - 5.0F) < 0.001F, "first heal should add 4, health " + afterFirst);
        helper.assertTrue(Math.abs(afterSecond - 5.0F) < 0.001F, "second heal in the same second should add 0, health " + afterSecond);
        helper.succeed();
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void playerDamageStartsCombatLock(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        ServerPlayer attacker = survivalPlayer(helper);
        helper.getLevel().getServer().setPvpAllowed(true); // the GameTest server starts with PvP off
        afterSpawnProtection(helper, () -> {
            boolean before = CdgGameplayEvents.isInCombatLock(victim);
            victim.hurt(helper.getLevel().damageSources().playerAttack(attacker), 1.0F);
            boolean after = CdgGameplayEvents.isInCombatLock(victim);
            boolean attackerLocked = CdgGameplayEvents.isInCombatLock(attacker);
            release(helper, victim);
            release(helper, attacker);
            helper.assertTrue(!before, "victim must not be locked before damage");
            helper.assertTrue(after, "victim must be locked after player damage");
            helper.assertTrue(!attackerLocked, "attacker must not be locked");
        });
    }
}
