package org.epochsofgenesis.gametest;

import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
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
}
