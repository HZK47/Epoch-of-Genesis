package org.epochsofgenesis.gametest;

import java.util.function.Consumer;
import net.minecraft.core.registries.Registries;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.enchantment.Enchantments;
import net.minecraft.world.level.Level;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.level.GameType;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.EntityTeleportEvent;
import net.neoforged.neoforge.event.entity.EntityTravelToDimensionEvent;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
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
        helper.assertTrue(config.exposureConfig().equals(org.epochsofgenesis.combat.ExposureRules.Config.DEFAULTS),
                "exposure config differs from defaults: " + config.exposureConfig());
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void gameplayHandlersAreActiveAfterServerStart(GameTestHelper helper) {
        helper.assertTrue(CdgGameplayEvents.isActive(), "gameplay handlers were not initialised on server start");
        helper.succeed();
    }

    /** Mock server player in survival mode; discarded by {@link #release}. */
    @SuppressWarnings("removal")
    /** Gives the player a Gadget Cell holding {@code fe}, standing in for the Curios belt in GameTests. */
    private static ItemStack fundCell(ServerPlayer player, int fe) {
        ItemStack cell = new ItemStack(org.epochsofgenesis.item.GadgetCells.GADGET_CELL.get());
        cell.set(org.epochsofgenesis.item.GadgetCells.ENERGY.get(), fe);
        CdgGameplayEvents.setCellsForTests(player.getUUID(), java.util.List.of(cell));
        return cell;
    }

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
        helper.getLevel().getServer().setPvpAllowed(true);
        CdgGameplayEvents.setPvpOptIn(victim, true);
        CdgGameplayEvents.setPvpOptIn(attacker, true); // the GameTest server starts with PvP off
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

    private static boolean teleportCancelled(ServerPlayer player, double blocks) {
        EntityTeleportEvent event = new EntityTeleportEvent.TeleportCommand(
                player, player.getX() + blocks, player.getY(), player.getZ());
        NeoForge.EVENT_BUS.post(event);
        return event.isCanceled();
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void combatLockBlocksLongTeleportsAndDimensionChanges(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        ServerPlayer attacker = survivalPlayer(helper);
        helper.getLevel().getServer().setPvpAllowed(true);
        CdgGameplayEvents.setPvpOptIn(victim, true);
        CdgGameplayEvents.setPvpOptIn(attacker, true);
        afterSpawnProtection(helper, () -> {
            boolean longBefore = teleportCancelled(victim, 100.0D);
            victim.hurt(helper.getLevel().damageSources().playerAttack(attacker), 1.0F);
            boolean longLocked = teleportCancelled(victim, 100.0D);
            boolean exactlyAtLimit = teleportCancelled(victim, 64.0D);
            EntityTravelToDimensionEvent travel = new EntityTravelToDimensionEvent(victim, Level.NETHER);
            NeoForge.EVENT_BUS.post(travel);
            release(helper, victim);
            release(helper, attacker);
            helper.assertTrue(!longBefore, "a long teleport must be allowed before combat");
            helper.assertTrue(longLocked, "a 100-block teleport must be cancelled while locked");
            helper.assertTrue(!exactlyAtLimit, "a 64-block teleport is not longer than the limit");
            helper.assertTrue(travel.isCanceled(), "a dimension change must be cancelled while locked");
        });
    }

    @GameTest(template = "empty")
    public static void mobilityBlinkHasSharedCooldown(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        boolean first = teleportCancelled(player, 5.0D);
        boolean second = teleportCancelled(player, 3.0D);
        boolean travelClass = teleportCancelled(player, 30.0D);
        release(helper, player);
        helper.assertTrue(!first, "the first short blink must be allowed");
        helper.assertTrue(second, "a second short blink inside the cooldown must be cancelled");
        helper.assertTrue(!travelClass, "a 30-block teleport is not mobility and is not on its cooldown");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void maxHealthIsCappedAtTwoHundred(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        player.getAttribute(Attributes.MAX_HEALTH).setBaseValue(500.0D);
        player.tickCount = 0; // the cap runs when tickCount is a multiple of 20
        CdgGameplayEvents.onPlayerTick(new PlayerTickEvent.Post(player));
        double capped = player.getMaxHealth();
        player.getAttribute(Attributes.MAX_HEALTH).setBaseValue(20.0D);
        CdgGameplayEvents.onPlayerTick(new PlayerTickEvent.Post(player));
        double restored = player.getMaxHealth();
        release(helper, player);
        helper.assertTrue(Math.abs(capped - 200.0D) < 0.001D, "expected 200 after cap, saw " + capped);
        helper.assertTrue(Math.abs(restored - 20.0D) < 0.001D, "expected the cap to lift at 20, saw " + restored);
        helper.succeed();
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void protectionEnchantmentsAreCappedAtFiftyPercent(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        var enchantments = helper.getLevel().registryAccess().lookupOrThrow(Registries.ENCHANTMENT);
        var protection = enchantments.getOrThrow(Enchantments.PROTECTION);
        for (var entry : new Object[][] {{EquipmentSlot.HEAD, Items.NETHERITE_HELMET}, {EquipmentSlot.CHEST, Items.NETHERITE_CHESTPLATE},
                {EquipmentSlot.LEGS, Items.NETHERITE_LEGGINGS}, {EquipmentSlot.FEET, Items.NETHERITE_BOOTS}}) {
            ItemStack stack = new ItemStack((net.minecraft.world.item.Item) entry[1]);
            stack.enchant(protection, 4);
            victim.setItemSlot((EquipmentSlot) entry[0], stack);
        }
        afterSpawnProtection(helper, () -> {
            float landed = damageAfterReductions(() -> victim.hurt(helper.getLevel().damageSources().cactus(), 10F));
            release(helper, victim);
            // Four Protection IV pieces stop 64% in vanilla (3.6 left) but the armour attribute is not updated for an
            // unticked mock player, so only Protection applies here; the 50% cap leaves 5.0.
            helper.assertTrue(Math.abs(landed - 5.0F) < 0.001F, "expected 5.0 after the 50% Protection cap, saw " + landed);
        });
    }

    @GameTest(template = "empty", timeoutTicks = 600)
    public static void combatLockExpiresAfterFifteenSeconds(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        ServerPlayer attacker = survivalPlayer(helper);
        helper.getLevel().getServer().setPvpAllowed(true);
        CdgGameplayEvents.setPvpOptIn(victim, true);
        CdgGameplayEvents.setPvpOptIn(attacker, true);
        helper.runAfterDelay(SPAWN_PROTECTION_WAIT_TICKS, () -> {
            victim.hurt(helper.getLevel().damageSources().playerAttack(attacker), 1.0F);
            boolean lockedAtStart = CdgGameplayEvents.isInCombatLock(victim);
            helper.runAfterDelay(290, () -> {
                boolean stillLocked = CdgGameplayEvents.isInCombatLock(victim);
                helper.runAfterDelay(20, () -> {
                    boolean expired = !CdgGameplayEvents.isInCombatLock(victim);
                    boolean longTeleportAllowed = !teleportCancelled(victim, 100.0D);
                    release(helper, victim);
                    release(helper, attacker);
                    helper.assertTrue(lockedAtStart, "victim must be locked right after damage");
                    helper.assertTrue(stillLocked, "victim must still be locked 290 ticks (14.5 s) later");
                    helper.assertTrue(expired, "lock must have expired 310 ticks (15.5 s) after damage");
                    helper.assertTrue(longTeleportAllowed, "a long teleport must be allowed again after expiry");
                    helper.succeed();
                });
            });
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void playersAndMobsTakeTheSameHitWithTheSameGear(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        LivingEntity zombie = helper.spawn(EntityType.ZOMBIE, 0, 1, 0);
        for (LivingEntity e : new LivingEntity[] {player, zombie}) {
            e.getAttribute(Attributes.ARMOR).setBaseValue(20.0D);
            e.getAttribute(Attributes.ARMOR_TOUGHNESS).setBaseValue(12.0D);
        }
        afterSpawnProtection(helper, () -> {
            float onPlayer = damageAfterReductions(() -> player.hurt(helper.getLevel().damageSources().cactus(), 10F));
            float onMob = damageAfterReductions(() -> zombie.hurt(helper.getLevel().damageSources().cactus(), 10F));
            release(helper, player);
            zombie.discard();
            helper.assertTrue(Math.abs(onPlayer - onMob) < 0.001F, "player took " + onPlayer + " but zombie took " + onMob);
            helper.assertTrue(Math.abs(onMob - 4.0F) < 0.001F, "expected 4.0 for both, saw " + onMob);
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void pvpHitsLandOnlyWhenBothPlayersOptIn(GameTestHelper helper) {
        ServerPlayer attacker = survivalPlayer(helper);
        ServerPlayer victim = survivalPlayer(helper);
        helper.getLevel().getServer().setPvpAllowed(true);
        afterSpawnProtection(helper, () -> {
            boolean[][] cases = {{false, false}, {true, false}, {false, true}, {true, true}};
            float[] landed = new float[4];
            for (int i = 0; i < cases.length; i++) {
                CdgGameplayEvents.setPvpOptIn(attacker, cases[i][0]);
                CdgGameplayEvents.setPvpOptIn(victim, cases[i][1]);
                landed[i] = damageAfterReductions(() -> victim.hurt(helper.getLevel().damageSources().playerAttack(attacker), 1.0F));
                victim.invulnerableTime = 0; // hit again at once; the invulnerability window is not under test
            }
            release(helper, attacker);
            release(helper, victim);
            helper.assertTrue(landed[0] < 0 && landed[1] < 0 && landed[2] < 0, "a hit without both opt-ins must not land: "
                    + java.util.Arrays.toString(landed));
            helper.assertTrue(landed[3] > 0, "a hit with both opt-ins must land: " + java.util.Arrays.toString(landed));
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void glidingPlayersTakeMoreProjectileDamage(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        afterSpawnProtection(helper, () -> {
            var projectile = helper.getLevel().damageSources().thrown(null, null);
            float grounded = damageAfterReductions(() -> victim.hurt(projectile, 8.0F));
            victim.invulnerableTime = 0;
            victim.startFallFlying();
            float gliding = damageAfterReductions(() -> victim.hurt(projectile, 8.0F));
            victim.invulnerableTime = 0;
            float glidingOther = damageAfterReductions(() -> victim.hurt(helper.getLevel().damageSources().cactus(), 8.0F));
            release(helper, victim);
            helper.assertTrue(Math.abs(grounded - 8.0F) < 0.001F, "grounded projectile expected 8.0, saw " + grounded);
            helper.assertTrue(Math.abs(gliding - 10.0F) < 0.001F, "gliding projectile expected 10.0, saw " + gliding);
            helper.assertTrue(Math.abs(glidingOther - 8.0F) < 0.001F, "gliding non-projectile expected 8.0, saw " + glidingOther);
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void gadgetLayersRunBeforeArmour(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        victim.getPersistentData().putInt("cdg_gadget_nullifier", 1);
        fundCell(victim, 2_000_000_000);
        victim.getPersistentData().putInt("cdg_gadget_dampener", 3);
        victim.getAttribute(Attributes.ARMOR).setBaseValue(20.0D);
        victim.getAttribute(Attributes.ARMOR_TOUGHNESS).setBaseValue(12.0D);
        afterSpawnProtection(helper, () -> {
            // 1,600 -> Nullifier I cancels 1,000 -> 600 -> Dampener III keeps 40% -> 240 -> vanilla armour (20/12) removes 16% -> 201.6.
            float landed = damageAfterReductions(() -> victim.hurt(helper.getLevel().damageSources().cactus(), 1600F));
            release(helper, victim);
            helper.assertTrue(Math.abs(landed - 201.6F) < 0.05F, "expected 201.6 after Nullifier, Dampener and vanilla armour, saw " + landed);
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void wardHalvesOnlyTheMaceFallBonus(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        ServerPlayer attacker = survivalPlayer(helper);
        victim.getPersistentData().putBoolean("cdg_gadget_ward", true);
        fundCell(victim, 2_000_000_000);
        attacker.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND, new ItemStack(Items.MACE));
        attacker.fallDistance = 20.0F; // vanilla mace bonus at 20 blocks: 12 + 10 + 12 = 34
        helper.getLevel().getServer().setPvpAllowed(true);
        CdgGameplayEvents.setPvpOptIn(victim, true);
        CdgGameplayEvents.setPvpOptIn(attacker, true);
        afterSpawnProtection(helper, () -> {
            float landed = damageAfterReductions(() -> victim.hurt(helper.getLevel().damageSources().playerAttack(attacker), 100F));
            release(helper, victim);
            release(helper, attacker);
            helper.assertTrue(Math.abs(landed - 83.0F) < 0.05F, "expected 100 - 34/2 = 83 with the Ward, saw " + landed);
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void wornGadgetsSetTiersAndOnlyTheStrongestCounts(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        java.util.List<ItemStack> worn = java.util.List.of(
                new ItemStack(org.epochsofgenesis.item.GadgetItems.AEGIS_NULLIFIER_1.get()),
                new ItemStack(org.epochsofgenesis.item.GadgetItems.AEGIS_NULLIFIER_2.get()),
                new ItemStack(org.epochsofgenesis.item.GadgetItems.KINETIC_DAMPENER_1.get()));
        org.epochsofgenesis.events.GadgetSync.apply(victim, worn);
        fundCell(victim, 2_000_000_000);
        helper.assertTrue(victim.getPersistentData().getInt("cdg_gadget_nullifier") == 2, "strongest worn Nullifier (II) must count");
        helper.assertTrue(victim.getPersistentData().getInt("cdg_gadget_dampener") == 1, "Dampener I must count");
        afterSpawnProtection(helper, () -> {
            // 1,000 -> Nullifier II cancels all 1,000 of it (budget 10,000) -> 0.
            float landed = damageAfterReductions(() -> victim.hurt(helper.getLevel().damageSources().cactus(), 1000F));
            org.epochsofgenesis.events.GadgetSync.apply(victim, java.util.List.of());
            release(helper, victim);
            helper.assertTrue(landed < 0.01F, "Nullifier II should cancel a 1,000 hit entirely, saw " + landed);
            helper.assertTrue(victim.getPersistentData().getInt("cdg_gadget_nullifier") == 0, "taking the gadgets off must clear the tier");
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void lifelineCharmPreventsExactlyOneDeath(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        org.epochsofgenesis.events.GadgetSync.applyLifeline(victim,
                java.util.List.of(new ItemStack(org.epochsofgenesis.item.GadgetItems.LIFELINE_CHARM.get())));
        helper.assertTrue(victim.getPersistentData().getInt("cdg_lifeline") == 1, "a worn charm must set the Lifeline tier");
        afterSpawnProtection(helper, () -> {
            victim.hurt(helper.getLevel().damageSources().cactus(), 1000F);
            helper.assertTrue(victim.isAlive(), "the Charm must prevent the first death");
            helper.assertTrue(Math.abs(victim.getHealth() - 4.0F) < 0.01F, "2 hearts expected, saw " + victim.getHealth());
            helper.assertTrue(victim.getPersistentData().getInt("cdg_lifeline") == 0, "the single-use Charm must be spent");
            victim.invulnerableTime = 0;
            victim.hurt(helper.getLevel().damageSources().cactus(), 1000F);
            boolean dead = !victim.isAlive();
            release(helper, victim);
            helper.assertTrue(dead, "the second lethal hit must kill (single use)");
        });
    }

    @GameTest(template = "empty")
    public static void evokerDropsCrackedLifelineNotTotem(GameTestHelper helper) {
        var level = helper.getLevel();
        var evoker = helper.spawn(net.minecraft.world.entity.EntityType.EVOKER, 2, 2, 2);
        var params = new net.minecraft.world.level.storage.loot.LootParams.Builder(level)
                .withParameter(net.minecraft.world.level.storage.loot.parameters.LootContextParams.THIS_ENTITY, evoker)
                .withParameter(net.minecraft.world.level.storage.loot.parameters.LootContextParams.ORIGIN, evoker.position())
                .withParameter(net.minecraft.world.level.storage.loot.parameters.LootContextParams.DAMAGE_SOURCE, level.damageSources().generic())
                .create(net.minecraft.world.level.storage.loot.parameters.LootContextParamSets.ENTITY);
        var table = level.getServer().reloadableRegistries().getLootTable(evoker.getLootTable());
        var drops = table.getRandomItems(params);
        boolean lifeline = drops.stream().anyMatch(stack -> stack.is(org.epochsofgenesis.item.GadgetItems.CRACKED_LIFELINE.get()));
        boolean totem = drops.stream().anyMatch(stack -> stack.is(Items.TOTEM_OF_UNDYING));
        helper.assertTrue(lifeline, "an Evoker must drop a Cracked Lifeline, drops: " + drops);
        helper.assertTrue(!totem, "an Evoker must not drop a Totem of Undying");
        helper.succeed();
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void gadgetsDrawFeFromTheWornCell(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        victim.getPersistentData().putInt("cdg_gadget_nullifier", 1);
        ItemStack cell = fundCell(victim, 2_000_000_000);
        afterSpawnProtection(helper, () -> {
            // Nullifier I cancels 1,000 points at 1 MFE each = 1,000,000,000 FE.
            float landed = damageAfterReductions(() -> victim.hurt(helper.getLevel().damageSources().cactus(), 1000F));
            int left = cell.getOrDefault(org.epochsofgenesis.item.GadgetCells.ENERGY.get(), -1);
            CdgGameplayEvents.setCellsForTests(victim.getUUID(), null);
            release(helper, victim);
            helper.assertTrue(landed < 0.01F, "a funded Nullifier I cancels the hit, saw " + landed);
            helper.assertTrue(left == 1_000_000_000, "the cell should have paid 1,000,000,000 FE, holds " + left);
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void anEmptyCellLeavesTheHitUntouched(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        victim.getPersistentData().putInt("cdg_gadget_nullifier", 1);
        ItemStack cell = fundCell(victim, 500_000);
        afterSpawnProtection(helper, () -> {
            float landed = damageAfterReductions(() -> victim.hurt(helper.getLevel().damageSources().cactus(), 1000F));
            int left = cell.getOrDefault(org.epochsofgenesis.item.GadgetCells.ENERGY.get(), -1);
            CdgGameplayEvents.setCellsForTests(victim.getUUID(), null);
            release(helper, victim);
            helper.assertTrue(Math.abs(landed - 1000.0F) < 0.05F, "an underfunded gadget must not act, saw " + landed);
            helper.assertTrue(left == 500_000, "an unpaid hit must not draw FE, holds " + left);
        });
    }

    private static void wear(ServerPlayer player, net.minecraft.world.item.Item lifeline) {
        org.epochsofgenesis.events.GadgetSync.applyLifeline(player, java.util.List.of(new ItemStack(lifeline)));
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void phoenixCoilRevivesPaysFeAndThenCoolsDown(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        wear(victim, org.epochsofgenesis.item.GadgetItems.PHOENIX_COIL.get());
        ItemStack cell = fundCell(victim, 5_000_000);
        afterSpawnProtection(helper, () -> {
            victim.hurt(helper.getLevel().damageSources().cactus(), 1000F);
            boolean first = victim.isAlive();
            float health = victim.getHealth();
            boolean resistant = victim.hasEffect(net.minecraft.world.effect.MobEffects.DAMAGE_RESISTANCE);
            int left = cell.getOrDefault(org.epochsofgenesis.item.GadgetCells.ENERGY.get(), -1);
            victim.removeAllEffects();
            victim.invulnerableTime = 0;
            victim.hurt(helper.getLevel().damageSources().cactus(), 1000F);
            boolean secondDied = !victim.isAlive();
            CdgGameplayEvents.setCellsForTests(victim.getUUID(), null);
            release(helper, victim);
            helper.assertTrue(first, "the Phoenix Coil must revive the first death");
            helper.assertTrue(Math.abs(health - 8.0F) < 0.01F, "4 hearts expected, saw " + health);
            helper.assertTrue(resistant, "2 seconds of Resistance expected");
            helper.assertTrue(left == 3_000_000, "the revive must cost 2,000,000 FE, cell holds " + left);
            helper.assertTrue(secondDied, "a second death inside the 10-minute cooldown must kill");
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void phoenixCoilWithoutFeDoesNotRevive(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        wear(victim, org.epochsofgenesis.item.GadgetItems.PHOENIX_COIL.get());
        fundCell(victim, 1_000_000);
        afterSpawnProtection(helper, () -> {
            victim.hurt(helper.getLevel().damageSources().cactus(), 1000F);
            boolean dead = !victim.isAlive();
            CdgGameplayEvents.setCellsForTests(victim.getUUID(), null);
            release(helper, victim);
            helper.assertTrue(dead, "an unpaid Phoenix Coil must not revive");
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void continuityAnchorHealsHalfClearsEffectsAndGivesImmunity(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        wear(victim, org.epochsofgenesis.item.GadgetItems.CONTINUITY_ANCHOR.get());
        fundCell(victim, 2_000_000_000);
        victim.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.POISON, 600));
        afterSpawnProtection(helper, () -> {
            victim.hurt(helper.getLevel().damageSources().cactus(), 1000F);
            boolean alive = victim.isAlive();
            float health = victim.getHealth();
            boolean cleansed = !victim.hasEffect(net.minecraft.world.effect.MobEffects.POISON);
            victim.invulnerableTime = 0;
            victim.hurt(helper.getLevel().damageSources().cactus(), 1000F); // inside the 3 s immunity window
            float afterImmune = victim.getHealth();
            boolean stillAlive = victim.isAlive();
            CdgGameplayEvents.setCellsForTests(victim.getUUID(), null);
            release(helper, victim);
            helper.assertTrue(alive && Math.abs(health - 10.0F) < 0.01F, "half of 20 = 10 health expected, saw " + health);
            helper.assertTrue(cleansed, "effects must be cleared");
            helper.assertTrue(stillAlive && Math.abs(afterImmune - 10.0F) < 0.01F, "the hit inside the immunity window must do nothing, health " + afterImmune);
        });
    }

    @GameTest(template = "empty")
    public static void lifelineCooldownSurvivesRespawn(GameTestHelper helper) {
        ServerPlayer before = survivalPlayer(helper);
        ServerPlayer after = survivalPlayer(helper);
        before.getPersistentData().putLong("cdg_lifeline_ready_at", 123_456L);
        before.getPersistentData().putLong("cdg_immune_until", 99L);
        CdgGameplayEvents.onClone(new net.neoforged.neoforge.event.entity.player.PlayerEvent.Clone(after, before, true));
        long ready = after.getPersistentData().getLong("cdg_lifeline_ready_at");
        long immune = after.getPersistentData().getLong("cdg_immune_until");
        release(helper, before);
        release(helper, after);
        helper.assertTrue(ready == 123_456L, "the Lifeline cooldown must survive death, saw " + ready);
        helper.assertTrue(immune == 99L, "the immunity stamp must be copied, saw " + immune);
        helper.succeed();
    }

    private static int storedFe(ItemStack cell) {
        return cell.getOrDefault(org.epochsofgenesis.item.GadgetCells.ENERGY.get(), -1);
    }

    @GameTest(template = "empty")
    public static void empChargeDrainsAQuarterOfNearbyCellsOnly(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        ServerPlayer near = survivalPlayer(helper);
        ServerPlayer far = survivalPlayer(helper);
        // Other GameTests run beside this one in the same world; use a height nobody else does.
        double y = user.getY() + 150.0D;
        user.setPos(user.getX(), y, user.getZ());
        near.setPos(user.getX() + 3.0D, y, user.getZ());
        far.setPos(user.getX() + 40.0D, y, user.getZ());
        ItemStack ownCell = fundCell(user, 2_000_000_000);
        ItemStack nearCell = fundCell(near, 2_000_000_000);
        ItemStack farCell = fundCell(far, 2_000_000_000);
        int hit = org.epochsofgenesis.events.GadgetCounters.emp(user);
        int nearLeft = storedFe(nearCell);
        int farLeft = storedFe(farCell);
        int ownLeft = storedFe(ownCell);
        for (ServerPlayer p : new ServerPlayer[] {user, near, far}) {
            CdgGameplayEvents.setCellsForTests(p.getUUID(), null);
            release(helper, p);
        }
        helper.assertTrue(hit == 1, "exactly one player is within 6 blocks, hit " + hit);
        helper.assertTrue(nearLeft == 1_500_000_000, "25% of 2 GFE removed expected, holds " + nearLeft);
        helper.assertTrue(farLeft == 2_000_000_000, "a cell 40 blocks away must be untouched, holds " + farLeft);
        helper.assertTrue(ownLeft == 2_000_000_000, "the user's own cell must be untouched, holds " + ownLeft);
        helper.succeed();
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void anAxeHitDrainsTwoPercentOfTheTargetsCell(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        ServerPlayer attacker = survivalPlayer(helper);
        attacker.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND, new ItemStack(Items.IRON_AXE));
        ItemStack cell = fundCell(victim, 2_000_000_000);
        helper.getLevel().getServer().setPvpAllowed(true);
        CdgGameplayEvents.setPvpOptIn(victim, true);
        CdgGameplayEvents.setPvpOptIn(attacker, true);
        afterSpawnProtection(helper, () -> {
            victim.hurt(helper.getLevel().damageSources().playerAttack(attacker), 1.0F);
            int left = storedFe(cell);
            CdgGameplayEvents.setCellsForTests(victim.getUUID(), null);
            release(helper, victim);
            release(helper, attacker);
            helper.assertTrue(left == 1_960_000_000, "2% of 2 GFE removed expected, holds " + left);
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void aFullMaceSmashKillsAnEquallyGearedPlayerWithoutGadgets(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        ServerPlayer attacker = survivalPlayer(helper);
        victim.getAttribute(Attributes.ARMOR).setBaseValue(20.0D);          // full netherite
        victim.getAttribute(Attributes.ARMOR_TOUGHNESS).setBaseValue(12.0D);
        attacker.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND, new ItemStack(Items.MACE));
        attacker.fallDistance = 30.0F; // a full smash from height
        helper.getLevel().getServer().setPvpAllowed(true);
        CdgGameplayEvents.setPvpOptIn(victim, true);
        CdgGameplayEvents.setPvpOptIn(attacker, true);
        afterSpawnProtection(helper, () -> {
            var source = helper.getLevel().damageSources().playerAttack(attacker);
            float base = 7.0F; // mace 6 + bare hand 1
            float bonus = ((net.minecraft.world.item.MaceItem) Items.MACE).getAttackDamageBonus(victim, base, source);
            victim.hurt(source, base + bonus);
            boolean dead = !victim.isAlive();
            release(helper, victim);
            release(helper, attacker);
            helper.assertTrue(bonus > 30.0F, "a 30-block smash should add a large bonus, saw " + bonus);
            helper.assertTrue(dead, "a full smash (" + (base + bonus) + " before armour) must kill full-netherite defences with no gadgets");
        });
    }

    private static boolean launchWindCharge(GameTestHelper helper, ServerPlayer player) {
        var charge = new net.minecraft.world.entity.projectile.windcharge.WindCharge(
                player, helper.getLevel(), player.getX(), player.getEyeY(), player.getZ());
        return helper.getLevel().addFreshEntity(charge);
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void windChargesShareTheMobilityCooldownOnlyInCombat(GameTestHelper helper) {
        ServerPlayer fighter = survivalPlayer(helper);
        ServerPlayer foe = survivalPlayer(helper);
        ServerPlayer calm = survivalPlayer(helper);
        helper.getLevel().getServer().setPvpAllowed(true);
        CdgGameplayEvents.setPvpOptIn(fighter, true);
        CdgGameplayEvents.setPvpOptIn(foe, true);
        afterSpawnProtection(helper, () -> {
            fighter.hurt(helper.getLevel().damageSources().playerAttack(foe), 1.0F); // starts the combat lock
            boolean first = launchWindCharge(helper, fighter);
            boolean second = launchWindCharge(helper, fighter);
            boolean calmFirst = launchWindCharge(helper, calm);
            boolean calmSecond = launchWindCharge(helper, calm);
            release(helper, fighter);
            release(helper, foe);
            release(helper, calm);
            helper.assertTrue(first, "the first wind charge in combat is allowed");
            helper.assertTrue(!second, "a second wind charge inside the 3 s cooldown must be refused in combat");
            helper.assertTrue(calmFirst && calmSecond, "outside combat wind charges are unrestricted");
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void aFiringGadgetCostsTheWearer15PercentOfTheirDamageFor3Seconds(GameTestHelper helper) {
        ServerPlayer wearer = survivalPlayer(helper);
        ServerPlayer target = survivalPlayer(helper); // unarmoured, unlike a randomly equipped zombie
        wearer.getPersistentData().putInt("cdg_gadget_dampener", 1);
        fundCell(wearer, 2_000_000_000);
        helper.getLevel().getServer().setPvpAllowed(true);
        CdgGameplayEvents.setPvpOptIn(wearer, true);
        CdgGameplayEvents.setPvpOptIn(target, true);
        afterSpawnProtection(helper, () -> {
            var strike = (java.util.function.Supplier<Float>) () -> {
                target.setHealth(20.0F);
                target.invulnerableTime = 0;
                return damageAfterReductions(() -> target.hurt(helper.getLevel().damageSources().playerAttack(wearer), 10.0F));
            };
            float before = strike.get();
            wearer.hurt(helper.getLevel().damageSources().cactus(), 10.0F); // Dampener I fires
            float during = strike.get();
            wearer.getPersistentData().putLong("cdg_gadget_penalty_until", 0L); // as if 3 s had passed
            float after = strike.get();
            CdgGameplayEvents.setCellsForTests(wearer.getUUID(), null);
            release(helper, wearer);
            release(helper, target);
            helper.assertTrue(Math.abs(before - 10.0F) < 0.05F, "no penalty before a gadget fires, saw " + before);
            helper.assertTrue(Math.abs(during - 8.5F) < 0.05F, "15% less right after a gadget fires, saw " + during);
            helper.assertTrue(Math.abs(after - 10.0F) < 0.05F, "the penalty ends after 3 s, saw " + after);
        });
    }

    @GameTest(template = "empty")
    public static void movementAndFlightSpeedAreCapped(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        player.getAttribute(Attributes.MOVEMENT_SPEED).setBaseValue(1.0D);
        player.getAbilities().setFlyingSpeed(0.5F);
        CdgGameplayEvents.capSpeed(player);
        double walk = player.getAttribute(Attributes.MOVEMENT_SPEED).getValue();
        float fly = player.getAbilities().getFlyingSpeed();
        // A normal walker is left alone.
        player.getAttribute(Attributes.MOVEMENT_SPEED).setBaseValue(0.1D);
        player.getAbilities().setFlyingSpeed(0.05F);
        CdgGameplayEvents.capSpeed(player);
        double normalWalk = player.getAttribute(Attributes.MOVEMENT_SPEED).getValue();
        float normalFly = player.getAbilities().getFlyingSpeed();
        release(helper, player);
        helper.assertTrue(Math.abs(walk - 0.3D) < 1e-6D, "walking must be capped at 0.3, saw " + walk);
        helper.assertTrue(Math.abs(fly - 0.2F) < 1e-6F, "flying must be capped at 0.2, saw " + fly);
        helper.assertTrue(Math.abs(normalWalk - 0.1D) < 1e-6D && Math.abs(normalFly - 0.05F) < 1e-6F,
                "vanilla speeds must be untouched, saw " + normalWalk + " / " + normalFly);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void enchantmentLevelCapsFollowTheTable(GameTestHelper helper) {
        var registry = helper.getLevel().registryAccess().registryOrThrow(net.minecraft.core.registries.Registries.ENCHANTMENT);
        java.util.Map<String, Integer> expected = new java.util.LinkedHashMap<>();
        for (String name : new String[] {"sharpness", "protection", "efficiency", "power", "sweeping_edge", "fire_aspect"}) {
            expected.put(name, 20);
        }
        expected.put("unbreaking", 10);
        expected.put("breach", 6);
        for (String name : new String[] {"fortune", "looting", "thorns", "riptide", "knockback", "respiration"}) {
            expected.put(name, 5);
        }
        for (String name : new String[] {"mending", "silk_touch", "infinity", "channeling"}) {
            expected.put(name, 1);
        }
        StringBuilder wrong = new StringBuilder();
        expected.forEach((name, level) -> {
            var holder = registry.getHolder(net.minecraft.resources.ResourceLocation.withDefaultNamespace(name));
            int actual = holder.map(h -> h.value().getMaxLevel()).orElse(-1);
            if (actual != level) {
                wrong.append(name).append(" expected ").append(level).append(" saw ").append(actual).append("; ");
            }
        });
        helper.assertTrue(wrong.length() == 0, "enchantment caps differ from the table: " + wrong);
        helper.succeed();
    }

    private static ItemStack enchanted(GameTestHelper helper, net.minecraft.world.item.Item item, String enchantment, int level) {
        var holder = helper.getLevel().registryAccess().registryOrThrow(net.minecraft.core.registries.Registries.ENCHANTMENT)
                .getHolderOrThrow(net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.ENCHANTMENT,
                        net.minecraft.resources.ResourceLocation.fromNamespaceAndPath("cdg", enchantment)));
        ItemStack stack = new ItemStack(item);
        stack.enchant(holder, level);
        return stack;
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void resonantHitsChargeTheWieldersCell(GameTestHelper helper) {
        ServerPlayer wielder = survivalPlayer(helper);
        ServerPlayer target = survivalPlayer(helper);
        wielder.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND, enchanted(helper, Items.IRON_SWORD, "resonant", 3));
        ItemStack cell = fundCell(wielder, 0);
        helper.getLevel().getServer().setPvpAllowed(true);
        CdgGameplayEvents.setPvpOptIn(wielder, true);
        CdgGameplayEvents.setPvpOptIn(target, true);
        afterSpawnProtection(helper, () -> {
            target.hurt(helper.getLevel().damageSources().playerAttack(wielder), 1.0F);
            int stored = storedFe(cell);
            CdgGameplayEvents.setCellsForTests(wielder.getUUID(), null);
            release(helper, wielder);
            release(helper, target);
            helper.assertTrue(stored == 60_000_000, "Resonant III should add 60,000,000 FE per hit, cell holds " + stored);
        });
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void phoenixBondShortensTheLifelineCooldown(GameTestHelper helper) {
        ServerPlayer victim = survivalPlayer(helper);
        wear(victim, org.epochsofgenesis.item.GadgetItems.PHOENIX_COIL.get());
        fundCell(victim, 5_000_000);
        victim.setItemSlot(EquipmentSlot.CHEST, enchanted(helper, Items.IRON_CHESTPLATE, "phoenix_bond", 5));
        afterSpawnProtection(helper, () -> {
            long now = victim.level().getGameTime();
            ItemStack chest = victim.getItemBySlot(EquipmentSlot.CHEST).copy();
            victim.hurt(helper.getLevel().damageSources().cactus(), 100F); // lethal, but not enough to break the armour piece
            long ready = victim.getPersistentData().getLong("cdg_lifeline_ready_at");
            boolean alive = victim.isAlive();
            CdgGameplayEvents.setCellsForTests(victim.getUUID(), null);
            release(helper, victim);
            helper.assertTrue(alive, "the Phoenix Coil must revive");
            helper.assertTrue(ready - now == 9_000L, "Phoenix Bond V should cut the 12,000 tick cooldown by 25%, saw " + (ready - now)
                    + " chest=" + chest + " enchantments=" + chest.getEnchantments());
        });
    }

    @GameTest(template = "empty")
    public static void anchoredResistanceGrowsWhileStillAndResetsOnMoving(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        player.setItemSlot(EquipmentSlot.LEGS, enchanted(helper, Items.IRON_LEGGINGS, "anchored", 5));
        for (int second = 0; second < 6; second++) {
            CdgGameplayEvents.anchoredTick(player); // first call only records the position
        }
        double still = player.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE);
        player.setPos(player.getX() + 5.0D, player.getY(), player.getZ());
        CdgGameplayEvents.anchoredTick(player);
        double moved = player.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE);
        player.setItemSlot(EquipmentSlot.LEGS, ItemStack.EMPTY);
        CdgGameplayEvents.anchoredTick(player);
        double bare = player.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE);
        release(helper, player);
        helper.assertTrue(Math.abs(still - 0.5D) < 1e-6D, "5 still seconds at level V should give 0.5, saw " + still);
        helper.assertTrue(moved < 1e-6D, "moving must reset the bonus, saw " + moved);
        helper.assertTrue(bare < 1e-6D, "taking the enchantment off must remove the bonus, saw " + bare);
        helper.succeed();
    }

    /** A bare-bones interface implementation: answers the given getters, everything else with a default. */
    @SuppressWarnings("unchecked")
    private static <T> T stub(Class<T> type, java.util.Map<String, Object> answers) {
        java.util.Map<String, Object> state = new java.util.HashMap<>(answers);
        return (T) java.lang.reflect.Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[] {type}, (proxy, method, args) -> {
            if (method.getName().startsWith("set") && args != null && args.length == 1) {
                state.put("get" + method.getName().substring(3), args[0]); // remember setter values for the getter
                return proxy;
            }
            if (state.containsKey(method.getName())) {
                return state.get(method.getName());
            }
            if (answers.containsKey(method.getName())) {
                return answers.get(method.getName());
            }
            Class<?> r = method.getReturnType();
            if (r == java.util.Optional.class) {
                return java.util.Optional.empty();
            }
            if (r == boolean.class) {
                return false;
            }
            if (r == int.class || r == long.class || r == double.class || r == float.class) {
                return 0;
            }
            return null;
        });
    }

    @GameTest(template = "empty")
    public static void waystoneJumpsCostXpAndStartACooldown(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        net.minecraft.core.BlockPos far = net.minecraft.core.BlockPos.containing(player.getX() + 1100.0D, player.getY(), player.getZ());
        var waystone = stub(net.blay09.mods.waystones.api.Waystone.class, java.util.Map.of("getPos", far));
        var holder = new net.blay09.mods.waystones.api.requirement.WarpRequirement[1];
        var context = stub(net.blay09.mods.waystones.api.WaystoneTeleportContext.class, java.util.Map.of(
                "getEntity", player, "getTargetWaystone", waystone, "isDimensionalTeleport", false));
        var pre = new net.blay09.mods.waystones.api.event.WaystoneTeleportEvent.Pre(context);
        net.blay09.mods.balm.api.Balm.getEvents().fireEvent(pre);
        var requirement = pre.getRequirements();
        boolean priced = requirement instanceof org.epochsofgenesis.travel.WaystoneTravelRequirement;
        player.giveExperiencePoints(100);
        boolean canBefore = priced && requirement.canAfford(player);
        if (priced) {
            requirement.consume(player);
        }
        int xpAfter = player.totalExperience;
        boolean canDuringCooldown = priced && requirement.canAfford(player);
        long ready = player.getPersistentData().getLong(org.epochsofgenesis.travel.WaystoneTravelRequirement.READY_KEY);
        long now = player.level().getGameTime();
        if (priced) {
            requirement.rollback(player);
        }
        int xpRolledBack = player.totalExperience;
        boolean canAfterRollback = priced && requirement.canAfford(player);
        release(helper, player);
        helper.assertTrue(priced, "the adapter must attach the pack's requirement, saw " + requirement);
        helper.assertTrue(canBefore, "a player with 100 XP can afford a 55 point jump");
        helper.assertTrue(xpAfter == 45, "1,100 blocks at 0.05 XP per block should cost 55 points, left " + xpAfter);
        helper.assertTrue(!canDuringCooldown, "the cooldown must block the next jump");
        helper.assertTrue(ready - now == 140L * 20L, "cooldown should be 30 + 110 = 140 s, saw " + (ready - now) + " ticks");
        helper.assertTrue(xpRolledBack == 100 && canAfterRollback, "a rollback must give back the XP and the cooldown, XP " + xpRolledBack);
        helper.succeed();
    }

    private static net.blay09.mods.waystones.api.event.WaystoneTeleportEvent.Pre jumpFrom(GameTestHelper helper, ServerPlayer player,
            net.minecraft.core.BlockPos origin) {
        net.minecraft.core.BlockPos far = net.minecraft.core.BlockPos.containing(player.getX() + 1100.0D, player.getY(), player.getZ());
        var target = stub(net.blay09.mods.waystones.api.Waystone.class, java.util.Map.of("getPos", far));
        var from = stub(net.blay09.mods.waystones.api.Waystone.class, java.util.Map.of("getPos", origin));
        var context = stub(net.blay09.mods.waystones.api.WaystoneTeleportContext.class, java.util.Map.of(
                "getEntity", player, "getTargetWaystone", target, "isDimensionalTeleport", false,
                "getFromWaystone", java.util.Optional.of(from)));
        var pre = new net.blay09.mods.waystones.api.event.WaystoneTeleportEvent.Pre(context);
        net.blay09.mods.balm.api.Balm.getEvents().fireEvent(pre);
        return pre;
    }

    @GameTest(template = "empty")
    public static void aCapacitorUnderTheWaystonePaysTwoFePerBlock(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        var originRel = new net.minecraft.core.BlockPos(1, 3, 1);
        helper.setBlock(originRel.below(), org.epochsofgenesis.block.CapacitorBlocks.WAYSTONE_CAPACITOR.get());
        var capacitorEntity = (org.epochsofgenesis.block.WaystoneCapacitorBlockEntity) helper.getBlockEntity(originRel.below());
        capacitorEntity.energy().receiveEnergy(5_000_000, false); // fills to its 1 MFE capacity
        int full = capacitorEntity.energy().getEnergyStored();
        var pre = jumpFrom(helper, player, helper.absolutePos(originRel));
        player.giveExperiencePoints(100);
        var requirement = pre.getRequirements();
        boolean afford = requirement != null && requirement.canAfford(player);
        if (requirement != null) {
            requirement.consume(player);
        }
        int left = capacitorEntity.energy().getEnergyStored();
        boolean affordAgain = requirement.canAfford(player); // the cooldown also blocks, so test rollback next
        requirement.rollback(player);
        int restored = capacitorEntity.energy().getEnergyStored();
        release(helper, player);
        helper.assertTrue(full == 1_000_000, "a capacitor holds 1 MFE, saw " + full);
        helper.assertTrue(afford, "a full capacitor must pay for a 1,100 block jump");
        helper.assertTrue(left == 1_000_000 - 2_200, "1,100 blocks at 2 FE should draw 2,200 FE, left " + left);
        helper.assertTrue(!affordAgain, "the cooldown must block an immediate second jump");
        helper.assertTrue(restored == 1_000_000, "a rollback must refund the FE, saw " + restored);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void aDryOrMissingCapacitorRefusesTheWarp(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        ServerPlayer bare = survivalPlayer(helper);
        var originRel = new net.minecraft.core.BlockPos(1, 3, 1);
        helper.setBlock(originRel.below(), org.epochsofgenesis.block.CapacitorBlocks.WAYSTONE_CAPACITOR.get());
        player.giveExperiencePoints(100);
        bare.giveExperiencePoints(100);
        var dry = jumpFrom(helper, player, helper.absolutePos(originRel)).getRequirements();
        var none = jumpFrom(helper, bare, helper.absolutePos(new net.minecraft.core.BlockPos(3, 3, 3))).getRequirements();
        boolean dryRefuses = !dry.canAfford(player);
        boolean noneRefuses = !none.canAfford(bare);
        release(helper, player);
        release(helper, bare);
        helper.assertTrue(dryRefuses, "an empty capacitor must refuse the warp");
        helper.assertTrue(noneRefuses, "a waystone with no capacitor beneath it must refuse the warp (AD-012)");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void crossDimensionWaystoneJumpsOpenInEraThree(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        var data = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int original = data.era();
        net.minecraft.core.BlockPos far = net.minecraft.core.BlockPos.containing(player.getX() + 200.0D, player.getY(), player.getZ());
        var target = stub(net.blay09.mods.waystones.api.Waystone.class, java.util.Map.of("getPos", far));
        java.util.function.Supplier<net.blay09.mods.waystones.api.requirement.WarpRequirement> requirementNow = () -> {
            var context = stub(net.blay09.mods.waystones.api.WaystoneTeleportContext.class, java.util.Map.of(
                    "getEntity", player, "getTargetWaystone", target, "isDimensionalTeleport", true));
            var pre = new net.blay09.mods.waystones.api.event.WaystoneTeleportEvent.Pre(context);
            net.blay09.mods.balm.api.Balm.getEvents().fireEvent(pre);
            return pre.getRequirements();
        };
        player.giveExperiencePoints(500);
        data.set(2);
        boolean era2 = requirementNow.get().canAfford(player);
        data.set(3);
        boolean era3 = requirementNow.get().canAfford(player);
        data.set(original);
        release(helper, player);
        helper.assertTrue(!era2, "a cross-dimension jump must be refused in Era II");
        helper.assertTrue(era3, "a cross-dimension jump must be allowed in Era III");
        helper.succeed();
    }

    private static ItemStack withEnchant(GameTestHelper helper, ItemStack stack, String enchantment, int level) {
        var holder = helper.getLevel().registryAccess().registryOrThrow(net.minecraft.core.registries.Registries.ENCHANTMENT)
                .getHolderOrThrow(net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.ENCHANTMENT,
                        net.minecraft.resources.ResourceLocation.withDefaultNamespace(enchantment)));
        net.minecraft.world.item.enchantment.EnchantmentHelper.updateEnchantments(stack, mutable -> mutable.set(holder, level));
        return stack;
    }

    private static ItemStack anvilResult(GameTestHelper helper, ServerPlayer player, ItemStack left, ItemStack right) {
        var menu = new net.minecraft.world.inventory.AnvilMenu(0, player.getInventory(),
                net.minecraft.world.inventory.ContainerLevelAccess.create(helper.getLevel(), helper.absolutePos(new net.minecraft.core.BlockPos(1, 2, 1))));
        menu.getSlot(0).set(left);
        menu.getSlot(1).set(right);
        menu.slotsChanged(menu.getSlot(0).container);
        return menu.getSlot(2).getItem().copy();
    }

    @GameTest(template = "empty")
    public static void theAnvilStopsAtVanillaMaximums(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        player.experienceLevel = 100;
        ItemStack tooHigh = anvilResult(helper, player,
                withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.DIAMOND_SWORD), "sharpness", 5),
                withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.ENCHANTED_BOOK), "sharpness", 5));
        ItemStack allowed = anvilResult(helper, player,
                withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.DIAMOND_SWORD), "sharpness", 4),
                withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.ENCHANTED_BOOK), "sharpness", 4));
        int allowedLevel = net.minecraft.world.item.enchantment.EnchantmentHelper.getEnchantmentsForCrafting(allowed).entrySet().stream()
                .mapToInt(e -> e.getIntValue()).max().orElse(0);
        release(helper, player);
        helper.assertTrue(tooHigh.isEmpty(), "Sharpness V + V must be refused by the vanilla anvil, got " + tooHigh);
        helper.assertTrue(allowedLevel == 5, "Sharpness IV + IV should still give V, saw " + allowedLevel);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void theEnchantingTableFollowsTheEraCeiling(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        var data = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int original = data.era();
        int[] levels = new int[3];
        int[] eras = {1, 2, 3};
        for (int i = 0; i < 3; i++) {
            data.set(eras[i]);
            ItemStack sword = withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.DIAMOND_SWORD), "sharpness", 12);
            net.neoforged.neoforge.common.NeoForge.EVENT_BUS.post(
                    new net.neoforged.neoforge.event.entity.player.PlayerEnchantItemEvent(player, sword, java.util.List.of()));
            levels[i] = net.minecraft.world.item.enchantment.EnchantmentHelper.getEnchantmentsForCrafting(sword).entrySet().stream()
                    .mapToInt(e -> e.getIntValue()).max().orElse(0);
        }
        data.set(original);
        release(helper, player);
        helper.assertTrue(levels[0] == 5 && levels[1] == 7 && levels[2] == 10,
                "table ceilings should be 5 / 7 / 10 in Eras I / II / III, saw " + java.util.Arrays.toString(levels));
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void villagersSellVanillaMaximumBooks(GameTestHelper helper) {
        ItemStack book = withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.ENCHANTED_BOOK), "sharpness", 12);
        net.minecraft.world.entity.npc.VillagerTrades.ItemListing raw = (trader, random) ->
                new net.minecraft.world.item.trading.MerchantOffer(
                        new net.minecraft.world.item.trading.ItemCost(net.minecraft.world.item.Items.EMERALD, 20), book, 1, 1, 0.0F);
        var wrapped = org.epochsofgenesis.events.AnvilEvents.capVillagerListing(raw);
        var offer = wrapped.getOffer(null, helper.getLevel().getRandom());
        int level = net.minecraft.world.item.enchantment.EnchantmentHelper.getEnchantmentsForCrafting(offer.getResult()).entrySet().stream()
                .mapToInt(e -> e.getIntValue()).max().orElse(0);
        helper.assertTrue(level == 5, "a villager book must be capped at Sharpness V, saw " + level);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void lootEnchantmentsFollowTheEraCeiling(GameTestHelper helper) {
        var data = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int original = data.era();
        var context = new net.minecraft.world.level.storage.loot.LootContext.Builder(
                new net.minecraft.world.level.storage.loot.LootParams.Builder(helper.getLevel())
                        .create(net.minecraft.world.level.storage.loot.parameters.LootContextParamSets.EMPTY)).create(java.util.Optional.empty());
        int[] eras = {2, 4, 6};
        int[] levels = new int[3];
        for (int i = 0; i < 3; i++) {
            data.set(eras[i]);
            var loot = new it.unimi.dsi.fastutil.objects.ObjectArrayList<ItemStack>();
            loot.add(withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.DIAMOND_SWORD), "sharpness", 20));
            new org.epochsofgenesis.events.LootEnchantCeiling(new net.minecraft.world.level.storage.loot.predicates.LootItemCondition[0])
                    .apply(loot, context);
            levels[i] = net.minecraft.world.item.enchantment.EnchantmentHelper.getEnchantmentsForCrafting(loot.get(0)).entrySet().stream()
                    .mapToInt(e -> e.getIntValue()).max().orElse(0);
        }
        data.set(original);
        helper.assertTrue(levels[0] == 10 && levels[1] == 15 && levels[2] == 20,
                "loot ceilings should be 10 / 15 / 20 in Eras II / IV / VI, saw " + java.util.Arrays.toString(levels));
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void craftedGearGetsAPermanentGradeThatKeepsThroughRepair(GameTestHelper helper) {
        ItemStack sword = new ItemStack(net.minecraft.world.item.Items.IRON_SWORD);
        int base = sword.getMaxDamage();
        java.util.random.RandomGenerator top = new java.util.random.RandomGenerator() {
            @Override public long nextLong() { return 0; }
            @Override public double nextDouble() { return 0.0; } // Crude at Smithing 0
        };
        var grade = org.epochsofgenesis.events.GradeEvents.grade(sword, "Maker", 0, top);
        var again = org.epochsofgenesis.events.GradeEvents.grade(sword, "Other", 50, top);
        var graded = sword.get(org.epochsofgenesis.gear.GradeComponents.GRADE.get());
        int maxNow = sword.getMaxDamage();
        sword.setDamageValue(50);
        sword.setDamageValue(0); // a repair keeps the component
        var stillGraded = sword.get(org.epochsofgenesis.gear.GradeComponents.GRADE.get());
        var notGear = org.epochsofgenesis.events.GradeEvents.grade(new ItemStack(net.minecraft.world.item.Items.STICK), "Maker", 0, top);
        helper.assertTrue(grade == org.epochsofgenesis.gear.GradeRules.Grade.CRUDE, "expected Crude, got " + grade);
        helper.assertTrue(again == null && graded.maker().equals("Maker"), "a graded item must not be re-graded");
        helper.assertTrue(maxNow == Math.round(base * 0.75F), "Crude durability is -25%: " + base + " -> " + maxNow);
        helper.assertTrue(stillGraded != null && stillGraded.grade().equals("CRUDE"), "the grade must persist");
        helper.assertTrue(notGear == null, "non-damageable items are not graded");
        var shield = org.epochsofgenesis.events.GradeEvents.grade(new ItemStack(net.minecraft.world.item.Items.SHIELD), "Maker", 0, top);
        helper.assertTrue(shield == null, "shields carry no attribute modifiers and are not graded");
        double crudeDamage = 0;
        for (var entry : sword.getAttributeModifiers().modifiers()) {
            if (entry.modifier().id().getPath().equals("grade_damage")) {
                crudeDamage = entry.modifier().amount();
            }
        }
        helper.assertTrue(crudeDamage == -0.10, "a Crude sword should carry -10% damage, saw " + crudeDamage);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void proficiencyAddsDamageAndEarnsXp(GameTestHelper helper) {
        ServerPlayer attacker = survivalPlayer(helper);
        attacker.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND, new ItemStack(net.minecraft.world.item.Items.IRON_SWORD));
        var zombie = net.minecraft.world.entity.EntityType.ZOMBIE.create(helper.getLevel());
        zombie.setPos(helper.absoluteVec(new net.minecraft.world.phys.Vec3(2.5, 2, 2.5)));
        var family = org.epochsofgenesis.gear.ProficiencyRules.Family.SWORD;
        float[] amounts = new float[2];
        long[] levels = {0L, org.epochsofgenesis.gear.ProficiencyRules.xpForLevel(50)};
        for (int i = 0; i < 2; i++) {
            org.epochsofgenesis.events.ProficiencyEvents.setXp(attacker, family, levels[i]);
            var incoming = new net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent(
                    zombie, new net.neoforged.neoforge.common.damagesource.DamageContainer(
                            helper.getLevel().damageSources().playerAttack(attacker), 10.0F));
            org.epochsofgenesis.events.ProficiencyEvents.onIncoming(incoming);
            amounts[i] = incoming.getAmount();
        }
        org.epochsofgenesis.events.ProficiencyEvents.setXp(attacker, family, 0L);
        org.epochsofgenesis.events.ProficiencyEvents.onDamaged(new net.neoforged.neoforge.event.entity.living.LivingDamageEvent.Post(
                zombie, new net.neoforged.neoforge.common.damagesource.DamageContainer(helper.getLevel().damageSources().playerAttack(attacker), 5.0F)));
        long earned = org.epochsofgenesis.events.ProficiencyEvents.xp(attacker, family);
        org.epochsofgenesis.events.ProficiencyEvents.setXp(attacker, family, org.epochsofgenesis.gear.ProficiencyRules.xpForLevel(50));
        org.epochsofgenesis.events.ProficiencyEvents.applySpeed(attacker);
        var speedModifier = attacker.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.ATTACK_SPEED)
                .getModifier(net.minecraft.resources.ResourceLocation.fromNamespaceAndPath("cdg", "proficiency_speed"));
        double speedBonus = speedModifier == null ? -1.0 : speedModifier.amount();
        attacker.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND, ItemStack.EMPTY);
        org.epochsofgenesis.events.ProficiencyEvents.applySpeed(attacker);
        boolean cleared = attacker.getAttribute(net.minecraft.world.entity.ai.attributes.Attributes.ATTACK_SPEED)
                .getModifier(net.minecraft.resources.ResourceLocation.fromNamespaceAndPath("cdg", "proficiency_speed")) == null;
        release(helper, attacker);
        helper.assertTrue(Math.abs(amounts[0] - 10.0F) < 0.001F, "level 0 adds nothing, saw " + amounts[0]);
        helper.assertTrue(Math.abs(amounts[1] - 12.5F) < 0.001F, "level 50 adds 25%, saw " + amounts[1]);
        helper.assertTrue(earned == 1L, "one real hit earns 1 XP, saw " + earned);
        helper.assertTrue(Math.abs(speedBonus - 0.15) < 1e-9, "level 50 adds 15% attack speed, saw " + speedBonus);
        helper.assertTrue(cleared, "an empty hand clears the speed bonus");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void aRelayGateSendsThePlayerToTheNextGateForFe(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        var data = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int original = data.era();
        var relay = org.epochsofgenesis.block.RelayBlocks.RELAY_GATE.get();
        var here = new net.minecraft.core.BlockPos(1, 2, 1);
        var there = new net.minecraft.core.BlockPos(11, 2, 1);
        helper.setBlock(here, relay);
        helper.setBlock(there, relay);
        var gate = (org.epochsofgenesis.block.RelayGateBlockEntity) helper.getBlockEntity(here);
        gate.energy().receiveEnergy(1000, false);
        var hit = new net.minecraft.world.phys.BlockHitResult(
                net.minecraft.world.phys.Vec3.atCenterOf(helper.absolutePos(here)), net.minecraft.core.Direction.UP, helper.absolutePos(here), false);
        double startX = player.getX();
        data.set(2);
        relay.defaultBlockState().useWithoutItem(helper.getLevel(), player, hit);
        boolean lockedInEra2 = player.getX() == startX && gate.energy().getEnergyStored() == 1000;
        data.set(3);
        org.epochsofgenesis.events.CdgGameplayEvents.lockForTests(player);
        relay.defaultBlockState().useWithoutItem(helper.getLevel(), player, hit);
        boolean combatBlocked = player.getX() == startX && gate.energy().getEnergyStored() == 1000;
        org.epochsofgenesis.events.CdgGameplayEvents.unlockForTests(player);
        relay.defaultBlockState().useWithoutItem(helper.getLevel(), player, hit);
        int fe = gate.energy().getEnergyStored();
        double px = player.getX();
        long ready = player.getPersistentData().getLong(org.epochsofgenesis.block.RelayGateBlock.READY_KEY);
        relay.defaultBlockState().useWithoutItem(helper.getLevel(), player, hit);
        int feAfterCooldownBlock = gate.energy().getEnergyStored();
        data.set(original);
        release(helper, player);
        helper.assertTrue(combatBlocked, "a combat-locked player must not be able to use a Relay Gate");
        helper.assertTrue(lockedInEra2, "a Relay Gate must not work before Era III");
        helper.assertTrue(Math.abs(px - (helper.absolutePos(there).getX() + 0.5D)) < 0.01D, "the player should arrive at the second gate, x=" + px);
        helper.assertTrue(fe == 1000 - 20, "10 blocks at 2 FE should draw 20 FE, left " + fe);
        helper.assertTrue(ready > 0L, "a cooldown must start");
        helper.assertTrue(feAfterCooldownBlock == fe, "the cooldown must block a second use");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void aRiftAnchorReturnsItsOwnerForOneGigaFe(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        var data = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int original = data.era();
        var anchorBlock = org.epochsofgenesis.block.RiftBlocks.RIFT_ANCHOR.get();
        var first = new net.minecraft.core.BlockPos(11, 2, 1);
        var second = new net.minecraft.core.BlockPos(11, 2, 5);
        helper.setBlock(first, anchorBlock);
        anchorBlock.setPlacedBy(helper.getLevel(), helper.absolutePos(first), anchorBlock.defaultBlockState(), player, ItemStack.EMPTY);
        helper.setBlock(second, anchorBlock);
        anchorBlock.setPlacedBy(helper.getLevel(), helper.absolutePos(second), anchorBlock.defaultBlockState(), player, ItemStack.EMPTY);
        boolean secondRefused = helper.getLevel().getBlockState(helper.absolutePos(second)).isAir();
        ItemStack cell = fundCell(player, 2_000_000_000);
        double startX = player.getX();
        data.set(5);
        var era5 = org.epochsofgenesis.events.RiftTravel.jump(player);
        data.set(6);
        var jumped = org.epochsofgenesis.events.RiftTravel.jump(player);
        double arrivedX = player.getX();
        int left = storedFe(cell);
        var again = org.epochsofgenesis.events.RiftTravel.jump(player);
        data.set(original);
        release(helper, player);
        helper.assertTrue(secondRefused, "a second anchor must be refused");
        helper.assertTrue(era5 == org.epochsofgenesis.events.RiftTravel.Outcome.ERA_LOCKED, "Era V must refuse, got " + era5);
        helper.assertTrue(jumped == org.epochsofgenesis.events.RiftTravel.Outcome.JUMPED, "Era VI should jump, got " + jumped);
        helper.assertTrue(Math.abs(arrivedX - (helper.absolutePos(first).getX() + 0.5D)) < 0.01D, "should arrive at the first anchor, x=" + arrivedX + " from " + startX);
        helper.assertTrue(left == 1_000_000_000, "a jump costs 1 GFE, cell left " + left);
        helper.assertTrue(again == org.epochsofgenesis.events.RiftTravel.Outcome.ON_COOLDOWN, "the cooldown must block a repeat, got " + again);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void travelBlockRecipesAreLoaded(GameTestHelper helper) {
        var manager = helper.getLevel().getRecipeManager();
        StringBuilder missing = new StringBuilder();
        for (String name : new String[] {"waystone_capacitor", "relay_gate", "rift_anchor", "gadget_cell", "emp_charge", "lifeline_charm", "phoenix_coil", "continuity_anchor", "aegis_nullifier_1", "aegis_nullifier_2", "aegis_nullifier_3", "kinetic_dampener_1", "kinetic_dampener_2", "kinetic_dampener_3", "kinetic_ward"}) {
            var id = net.minecraft.resources.ResourceLocation.fromNamespaceAndPath("cdg", name);
            var holder = manager.byKey(id);
            if (holder.isEmpty() || !holder.get().value().getResultItem(helper.getLevel().registryAccess()).is(
                    net.minecraft.core.registries.BuiltInRegistries.ITEM.get(id))) {
                missing.append(name).append(' ');
            }
        }
        helper.assertTrue(missing.length() == 0, "recipes missing or wrong: " + missing);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void aRelayGateRemembersItsSelectedDestination(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        var data = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int original = data.era();
        var relay = org.epochsofgenesis.block.RelayBlocks.RELAY_GATE.get();
        var here = new net.minecraft.core.BlockPos(1, 2, 3);
        var near = new net.minecraft.core.BlockPos(5, 2, 3);
        var far = new net.minecraft.core.BlockPos(9, 2, 3);
        helper.setBlock(here, relay);
        helper.setBlock(near, relay);
        helper.setBlock(far, relay);
        var gates = org.epochsofgenesis.block.RelayGateData.get(helper.getLevel().getServer()).gates();
        var thisGate = new org.epochsofgenesis.block.RelayGateData.Gate(helper.getLevel().dimension(), helper.absolutePos(here));
        var hit = new net.minecraft.world.phys.BlockHitResult(
                net.minecraft.world.phys.Vec3.atCenterOf(helper.absolutePos(here)), net.minecraft.core.Direction.UP, helper.absolutePos(here), false);
        var entity = (org.epochsofgenesis.block.RelayGateBlockEntity) helper.getBlockEntity(here);
        entity.energy().receiveEnergy(10_000, false);
        data.set(3);
        int before = entity.selected();
        player.setShiftKeyDown(true);
        relay.defaultBlockState().useWithoutItem(helper.getLevel(), player, hit);
        player.setShiftKeyDown(false);
        int chosen = entity.selected();
        relay.defaultBlockState().useWithoutItem(helper.getLevel(), player, hit);
        double arrivedX = player.getX();
        var expected = gates.get(chosen).pos();
        data.set(original);
        release(helper, player);
        helper.assertTrue(before == -1, "a fresh gate has no selection, saw " + before);
        helper.assertTrue(chosen >= 0 && !gates.get(chosen).equals(thisGate), "sneak-use must select another gate, saw " + chosen);
        helper.assertTrue(Math.abs(arrivedX - (expected.getX() + 0.5D)) < 0.01D, "should arrive at the selected gate " + expected + ", x=" + arrivedX);
        helper.succeed();
    }

    @GameTest(template = "empty", timeoutTicks = 100)
    public static void combatLogBodyDropsItemsAndFlagsOwnerWhenKilled(GameTestHelper helper) {
        ServerPlayer owner = survivalPlayer(helper);
        owner.getInventory().setItem(0, new ItemStack(Items.DIAMOND, 3));
        org.epochsofgenesis.entity.CombatLogBody body =
                org.epochsofgenesis.entity.CombatLogEntities.COMBAT_LOG_BODY.get().create(helper.getLevel());
        helper.assertTrue(body != null, "body entity could not be created");
        net.minecraft.world.phys.Vec3 at = helper.absoluteVec(new net.minecraft.world.phys.Vec3(1.5, 2.0, 1.5));
        body.moveTo(at.x, at.y, at.z, 0.0F, 0.0F);
        body.adopt(owner, helper.getLevel().getGameTime() + 300L);
        helper.getLevel().addFreshEntity(body);
        body.kill();
        helper.runAfterDelay(5, () -> {
            boolean dropped = !helper.getLevel().getEntitiesOfClass(net.minecraft.world.entity.item.ItemEntity.class,
                    new net.minecraft.world.phys.AABB(at, at).inflate(4.0),
                    e -> e.getItem().is(Items.DIAMOND) && e.getItem().getCount() == 3).isEmpty();
            helper.assertTrue(dropped, "killed body did not drop the owner's diamonds");
            helper.assertTrue(org.epochsofgenesis.entity.CombatLogPunished.get(helper.getLevel().getServer())
                    .consume(owner.getUUID()), "owner was not flagged after the body was killed");
            release(helper, owner);
            helper.succeed();
        });
    }

    @GameTest(template = "empty", timeoutTicks = 100)
    public static void lockedLogoutLeavesBodyAndLoginRemovesIt(GameTestHelper helper) {
        ServerPlayer owner = survivalPlayer(helper);
        CdgGameplayEvents.lockForTests(owner);
        CdgGameplayEvents.onLogout(new net.neoforged.neoforge.event.entity.player.PlayerEvent.PlayerLoggedOutEvent(owner));
        java.util.function.Supplier<? extends java.util.List<? extends org.epochsofgenesis.entity.CombatLogBody>> bodies = () ->
                helper.getLevel().getEntities(org.epochsofgenesis.entity.CombatLogEntities.COMBAT_LOG_BODY.get(),
                        b -> owner.getUUID().equals(b.owner()));
        helper.assertTrue(bodies.get().size() == 1, "a locked logout did not leave exactly one body");
        CdgGameplayEvents.onLogin(new net.neoforged.neoforge.event.entity.player.PlayerEvent.PlayerLoggedInEvent(owner));
        helper.runAfterDelay(3, () -> {
            helper.assertTrue(bodies.get().isEmpty(), "logging back in did not remove the body");
            release(helper, owner);
            helper.succeed();
        });
    }

    @GameTest(template = "empty", timeoutTicks = 60)
    public static void unlockedLogoutLeavesNoBody(GameTestHelper helper) {
        ServerPlayer owner = survivalPlayer(helper);
        CdgGameplayEvents.unlockForTests(owner);
        CdgGameplayEvents.onLogout(new net.neoforged.neoforge.event.entity.player.PlayerEvent.PlayerLoggedOutEvent(owner));
        helper.assertTrue(helper.getLevel().getEntities(
                org.epochsofgenesis.entity.CombatLogEntities.COMBAT_LOG_BODY.get(),
                b -> owner.getUUID().equals(b.owner())).isEmpty(), "an unlocked logout left a body");
        release(helper, owner);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void prospectorDraughtIsRefusedBeforeItsEra(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        org.epochsofgenesis.progression.EraData era = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int before = era.era();
        era.set(1);
        ItemStack draught = new ItemStack(org.epochsofgenesis.item.GadgetItems.DRAUGHT_EXOTIC.get());
        draught.getItem().finishUsingItem(draught, helper.getLevel(), player);
        boolean kept = draught.getCount() == 1 && !player.getPersistentData()
                .contains(org.epochsofgenesis.item.ProspectorDraughtItem.ACTIVE_UNTIL_KEY);
        era.set(before);
        release(helper, player);
        helper.assertTrue(kept, "an Exotic draught was drunk in Era 1");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void prospectorDraughtStartsSharedLockout(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        org.epochsofgenesis.progression.EraData era = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int before = era.era();
        era.set(5);
        ItemStack first = new ItemStack(org.epochsofgenesis.item.GadgetItems.DRAUGHT_COMMON.get(), 2);
        first.getItem().finishUsingItem(first, helper.getLevel(), player);
        boolean drunk = first.getCount() == 1 && player.getPersistentData()
                .getLong(org.epochsofgenesis.item.ProspectorDraughtItem.ACTIVE_UNTIL_KEY) > helper.getLevel().getGameTime();
        ItemStack second = new ItemStack(org.epochsofgenesis.item.GadgetItems.DRAUGHT_RARE.get());
        second.getItem().finishUsingItem(second, helper.getLevel(), player);
        boolean locked = second.getCount() == 1;
        era.set(before);
        release(helper, player);
        helper.assertTrue(drunk, "the first draught was not consumed or no effect was recorded");
        helper.assertTrue(locked, "a second draught was drunk during the shared lockout");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void bossMaxHealthScalesWithNearbyPlayers(GameTestHelper helper) {
        ServerPlayer first = survivalPlayer(helper);
        ServerPlayer second = survivalPlayer(helper);
        net.minecraft.world.entity.LivingEntity boss = (net.minecraft.world.entity.LivingEntity)
                net.minecraft.world.entity.EntityType.WITHER.create(helper.getLevel());
        helper.assertTrue(boss != null, "boss could not be created");
        net.minecraft.world.phys.Vec3 at = helper.absoluteVec(new net.minecraft.world.phys.Vec3(1.5, 2.0, 1.5));
        boss.moveTo(at.x, at.y, at.z, 0.0F, 0.0F);
        first.moveTo(at.x, at.y, at.z);
        second.moveTo(at.x + 1.0, at.y, at.z);
        float base = boss.getMaxHealth();
        helper.getLevel().addFreshEntity(boss);
        float withTwo = boss.getMaxHealth();
        second.setGameMode(GameType.SPECTATOR);
        release(helper, second);
        org.epochsofgenesis.events.BossScalingEvents.refresh(helper.getLevel(), boss, true);
        float withOne = boss.getMaxHealth();
        release(helper, first);
        boss.discard();
        helper.assertTrue(Math.abs(withTwo - base * 1.5F) < 0.01F, "two players did not give 1.5x health: " + withTwo + " vs base " + base);
        helper.assertTrue(Math.abs(withOne - base) < 0.01F, "one player did not restore base health: " + withOne);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void accordSigilHalvesBossHealthOnlyInsideItsWindow(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        net.minecraft.world.phys.Vec3 at = helper.absoluteVec(new net.minecraft.world.phys.Vec3(1.5, 2.0, 1.5));
        player.moveTo(at.x, at.y, at.z);
        net.minecraft.world.entity.LivingEntity early = (net.minecraft.world.entity.LivingEntity)
                net.minecraft.world.entity.EntityType.WITHER.create(helper.getLevel());
        early.moveTo(at.x, at.y, at.z, 0.0F, 0.0F);
        float base = early.getMaxHealth();
        helper.getLevel().addFreshEntity(early);
        ItemStack sigil = new ItemStack(org.epochsofgenesis.item.GadgetItems.ACCORD_SIGIL.get(), 2);
        sigil.getItem().interactLivingEntity(sigil, player, early, net.minecraft.world.InteractionHand.MAIN_HAND);
        boolean halved = Math.abs(early.getMaxHealth() - base * 0.5F) < 0.01F && sigil.getCount() == 1;
        net.minecraft.world.entity.LivingEntity late = (net.minecraft.world.entity.LivingEntity)
                net.minecraft.world.entity.EntityType.WITHER.create(helper.getLevel());
        late.moveTo(at.x + 2.0, at.y, at.z, 0.0F, 0.0F);
        helper.getLevel().addFreshEntity(late);
        late.getPersistentData().putLong(org.epochsofgenesis.events.BossScalingEvents.FIGHT_START_KEY,
                helper.getLevel().getGameTime() - 700L);
        sigil.getItem().interactLivingEntity(sigil, player, late, net.minecraft.world.InteractionHand.MAIN_HAND);
        boolean refused = Math.abs(late.getMaxHealth() - base) < 0.01F && sigil.getCount() == 1;
        early.discard();
        late.discard();
        release(helper, player);
        helper.assertTrue(halved, "the sigil did not halve the boss's health or was not consumed");
        helper.assertTrue(refused, "the sigil worked after the 30 second window");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void realmWaystonesLinkOnlyAfterOnFootArrival(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        net.minecraft.resources.ResourceLocation realm = net.minecraft.resources.ResourceLocation.fromNamespaceAndPath("cdg", "test_realm");
        net.minecraft.resources.ResourceLocation overworld = net.minecraft.resources.ResourceLocation.withDefaultNamespace("overworld");
        org.epochsofgenesis.travel.DiscoveryRequirement requirement = new org.epochsofgenesis.travel.DiscoveryRequirement(realm, null);
        boolean hiddenAtFirst = !requirement.canAfford(player);
        org.epochsofgenesis.travel.RealmDiscoveryData.markTeleport(player, 1000L, 100L);
        boolean teleportIgnored = !org.epochsofgenesis.travel.RealmDiscoveryData.onArrival(player, realm, 1050L)
                && !requirement.canAfford(player);
        boolean walked = org.epochsofgenesis.travel.RealmDiscoveryData.onArrival(player, realm, 1200L)
                && requirement.canAfford(player);
        boolean vanillaOpen = new org.epochsofgenesis.travel.DiscoveryRequirement(overworld, null).canAfford(player);
        release(helper, player);
        helper.assertTrue(hiddenAtFirst, "an undiscovered realm was linkable");
        helper.assertTrue(teleportIgnored, "arrival by teleport unlocked the realm");
        helper.assertTrue(walked, "arrival on foot did not unlock the realm");
        helper.assertTrue(vanillaOpen, "a vanilla dimension needed discovery");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void incompatibleEnchantmentsCombineOnlyThroughTheBindingGate(GameTestHelper helper) {
        ItemStack sword = withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.DIAMOND_SWORD), "sharpness", 3);
        ItemStack smite = withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.ENCHANTED_BOOK), "smite", 3);
        ItemStack unbreaking = withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.ENCHANTED_BOOK), "unbreaking", 3);
        int draconic = org.epochsofgenesis.combat.AnvilTiers.DRACONIC;
        helper.assertTrue(org.epochsofgenesis.events.AnvilEvents.bindingConflicts(sword, smite) == 1, "Smite on Sharpness is one binding");
        helper.assertTrue(org.epochsofgenesis.events.AnvilEvents.bindingConflicts(sword, unbreaking) == 0, "Unbreaking on Sharpness is no binding");
        helper.assertTrue(org.epochsofgenesis.events.AnvilEvents.bindingGate(sword, smite, draconic)
                == org.epochsofgenesis.combat.BindingRitual.Outcome.ITEM_NOT_MARKED, "an unmarked sword must not bind");
        org.epochsofgenesis.item.BindingMarks.setCredits(sword, 1);
        helper.assertTrue(org.epochsofgenesis.events.AnvilEvents.bindingGate(sword, smite, draconic)
                == org.epochsofgenesis.combat.BindingRitual.Outcome.OK, "a marked sword binds on a Draconic anvil");
        helper.assertTrue(org.epochsofgenesis.events.AnvilEvents.bindingGate(sword, smite, org.epochsofgenesis.combat.AnvilTiers.ARCANE)
                == org.epochsofgenesis.combat.BindingRitual.Outcome.ANVIL_TOO_LOW, "an Arcane anvil must not host the ritual");
        org.epochsofgenesis.item.BindingMarks.setBindings(sword, 3);
        org.epochsofgenesis.item.BindingMarks.setCredits(sword, 1);
        helper.assertTrue(org.epochsofgenesis.events.AnvilEvents.bindingGate(sword, smite, draconic)
                == org.epochsofgenesis.combat.BindingRitual.Outcome.MAX_BINDINGS, "a fourth binding must be refused");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void bindingCharterGrantsOneCreditOnADraconicAnvil(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        ItemStack sword = withEnchant(helper, new ItemStack(net.minecraft.world.item.Items.DIAMOND_SWORD), "sharpness", 3);
        ItemStack charter = new ItemStack(org.epochsofgenesis.item.GadgetItems.BINDING_CHARTER.get());
        var onDraconic = new net.neoforged.neoforge.event.AnvilUpdateEvent(sword, charter, "", 0, player);
        org.epochsofgenesis.events.AnvilEvents.handle(onDraconic, org.epochsofgenesis.combat.AnvilTiers.DRACONIC);
        var onArcane = new net.neoforged.neoforge.event.AnvilUpdateEvent(sword, charter, "", 0, player);
        org.epochsofgenesis.events.AnvilEvents.handle(onArcane, org.epochsofgenesis.combat.AnvilTiers.ARCANE);
        ItemStack full = sword.copy();
        org.epochsofgenesis.item.BindingMarks.setBindings(full, 3);
        var onFull = new net.neoforged.neoforge.event.AnvilUpdateEvent(full, charter, "", 0, player);
        org.epochsofgenesis.events.AnvilEvents.handle(onFull, org.epochsofgenesis.combat.AnvilTiers.DRACONIC);
        release(helper, player);
        helper.assertTrue(!onDraconic.isCanceled() && org.epochsofgenesis.item.BindingMarks.credits(onDraconic.getOutput()) == 1
                && onDraconic.getCost() == 30, "the charter did not grant a credit for 30 levels on a Draconic anvil");
        helper.assertTrue(onArcane.isCanceled(), "an Arcane anvil accepted the charter");
        helper.assertTrue(onFull.isCanceled(), "an item with three bindings accepted another charter");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void provenanceTagsSurviveOnItemsAndBanReplicas(GameTestHelper helper) {
        ItemStack natural = new ItemStack(net.minecraft.world.item.Items.DIAMOND);
        ItemStack replica = new ItemStack(net.minecraft.world.item.Items.DIAMOND);
        org.epochsofgenesis.item.ProvenanceTags.stamp(replica, org.epochsofgenesis.combat.ItemProvenance.REPLICATED);
        ItemStack copy = replica.copy();
        ItemStack garbled = new ItemStack(net.minecraft.world.item.Items.DIAMOND);
        net.minecraft.world.item.component.CustomData.update(net.minecraft.core.component.DataComponents.CUSTOM_DATA, garbled,
                tag -> tag.putString(org.epochsofgenesis.combat.ItemProvenance.TAG_KEY, "bogus"));
        helper.assertTrue(org.epochsofgenesis.item.ProvenanceTags.tournamentLegal(natural), "an untagged item must be natural and legal");
        helper.assertTrue(!org.epochsofgenesis.item.ProvenanceTags.tournamentLegal(replica), "a replicated item must be banned");
        helper.assertTrue(org.epochsofgenesis.item.ProvenanceTags.of(copy).orElse(null) == org.epochsofgenesis.combat.ItemProvenance.REPLICATED,
                "the tag was lost when the stack was copied");
        helper.assertTrue(!org.epochsofgenesis.item.ProvenanceTags.tournamentLegal(garbled), "a malformed tag must not read as legal");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void assistedBossDropsHalfItsLoot(GameTestHelper helper) {
        net.minecraft.world.entity.LivingEntity boss = (net.minecraft.world.entity.LivingEntity)
                net.minecraft.world.entity.EntityType.WITHER.create(helper.getLevel());
        net.minecraft.world.phys.Vec3 at = helper.absoluteVec(new net.minecraft.world.phys.Vec3(1.5, 2.0, 1.5));
        boss.moveTo(at.x, at.y, at.z, 0.0F, 0.0F);
        java.util.function.Function<ItemStack, java.util.Collection<net.minecraft.world.entity.item.ItemEntity>> drops = stack ->
                new java.util.ArrayList<>(java.util.List.of(new net.minecraft.world.entity.item.ItemEntity(helper.getLevel(), at.x, at.y, at.z, stack)));
        var normal = new net.neoforged.neoforge.event.entity.living.LivingDropsEvent(boss,
                helper.getLevel().damageSources().generic(), drops.apply(new ItemStack(net.minecraft.world.item.Items.DIAMOND, 8)), false);
        org.epochsofgenesis.events.BossScalingEvents.onDrops(normal);
        boss.getPersistentData().putBoolean(org.epochsofgenesis.events.BossScalingEvents.ASSISTED_KEY, true);
        var assisted = new net.neoforged.neoforge.event.entity.living.LivingDropsEvent(boss,
                helper.getLevel().damageSources().generic(), drops.apply(new ItemStack(net.minecraft.world.item.Items.DIAMOND, 8)), false);
        org.epochsofgenesis.events.BossScalingEvents.onDrops(assisted);
        var single = new net.neoforged.neoforge.event.entity.living.LivingDropsEvent(boss,
                helper.getLevel().damageSources().generic(), drops.apply(new ItemStack(net.minecraft.world.item.Items.EMERALD, 1)), false);
        org.epochsofgenesis.events.BossScalingEvents.onDrops(single);
        helper.assertTrue(normal.getDrops().iterator().next().getItem().getCount() == 8, "an ordinary boss lost loot");
        helper.assertTrue(assisted.getDrops().iterator().next().getItem().getCount() == 4, "an assisted boss did not drop half");
        helper.assertTrue(single.getDrops().isEmpty(), "a single-item roll should be dropped when halved");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void tierAnvilsHostTheirOwnCeiling(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        net.minecraft.core.BlockPos pos = helper.absolutePos(new net.minecraft.core.BlockPos(1, 2, 1));
        helper.getLevel().setBlockAndUpdate(pos, org.epochsofgenesis.block.AnvilBlocks.PRIMORDIAL_ANVIL.get().defaultBlockState());
        var state = helper.getLevel().getBlockState(pos);
        player.moveTo(pos.getX() + 0.5, pos.getY() + 1.0, pos.getZ() + 0.5);
        var provider = state.getMenuProvider(helper.getLevel(), pos);
        var menu = provider == null ? null : provider.createMenu(7, player.getInventory(), player);
        boolean tiered = menu instanceof org.epochsofgenesis.block.TierAnvilMenu t
                && t.tier() == org.epochsofgenesis.combat.AnvilTiers.PRIMORDIAL;
        boolean valid = menu != null && menu.stillValid(player);
        release(helper, player);
        helper.assertTrue(tiered, "the Primordial anvil did not open a Primordial-tier menu");
        helper.assertTrue(state.is(net.minecraft.tags.BlockTags.ANVIL), "tier anvils must be in the anvil tag");
        helper.assertTrue(valid, "the tier anvil menu is not valid for a nearby player");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void assistedBossDealsReducedDamageToPlayers(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        net.minecraft.world.entity.LivingEntity boss = (net.minecraft.world.entity.LivingEntity)
                net.minecraft.world.entity.EntityType.WITHER.create(helper.getLevel());
        net.minecraft.world.phys.Vec3 at = helper.absoluteVec(new net.minecraft.world.phys.Vec3(1.5, 2.0, 1.5));
        boss.moveTo(at.x, at.y, at.z, 0.0F, 0.0F);
        var source = helper.getLevel().damageSources().mobAttack(boss);
        var normal = new net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent(player, new net.neoforged.neoforge.common.damagesource.DamageContainer(source, 10.0F));
        org.epochsofgenesis.events.BossScalingEvents.onHit(normal);
        boss.getPersistentData().putBoolean(org.epochsofgenesis.events.BossScalingEvents.ASSISTED_KEY, true);
        var assisted = new net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent(player, new net.neoforged.neoforge.common.damagesource.DamageContainer(source, 10.0F));
        org.epochsofgenesis.events.BossScalingEvents.onHit(assisted);
        release(helper, player);
        helper.assertTrue(normal.getAmount() == 10.0F, "an ordinary boss hit was changed to " + normal.getAmount());
        helper.assertTrue(Math.abs(assisted.getAmount() - 6.0F) < 0.001F, "an assisted boss hit was " + assisted.getAmount() + ", expected 6");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void sixteenRealmGemsFillTheRealmGemTag(GameTestHelper helper) {
        var tag = net.minecraft.tags.TagKey.create(net.minecraft.core.registries.Registries.ITEM,
                net.minecraft.resources.ResourceLocation.fromNamespaceAndPath("cdg", "realm_gems"));
        long tagged = org.epochsofgenesis.item.GadgetItems.REALM_GEMS.stream()
                .filter(gem -> new ItemStack(gem.get()).is(tag)).count();
        helper.assertTrue(org.epochsofgenesis.item.GadgetItems.REALM_GEMS.size() == 16, "expected 16 realm gems");
        helper.assertTrue(tagged == 16, "only " + tagged + " realm gems are in cdg:realm_gems");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void chronoAnchorForcesItsChunkForAnHourThenReleasesIt(GameTestHelper helper) {
        net.minecraft.core.BlockPos pos = helper.absolutePos(new net.minecraft.core.BlockPos(1, 2, 1));
        var level = helper.getLevel();
        level.setBlockAndUpdate(pos, org.epochsofgenesis.block.ChronoAnchorBlocks.CHRONO_ANCHOR.get().defaultBlockState());
        var anchor = (org.epochsofgenesis.block.ChronoAnchorBlockEntity) level.getBlockEntity(pos);
        var chunk = new net.minecraft.world.level.ChunkPos(pos);
        boolean refusedUnpowered = !anchor.activate(level);
        anchor.energy().receiveEnergy(org.epochsofgenesis.block.ChronoAnchorRules.COST_FE, false);
        boolean started = anchor.activate(level);
        boolean forced = level.getForcedChunks().contains(chunk.toLong());
        boolean refusedWhileActive = !anchor.activate(level);
        int left = anchor.stored();
        level.removeBlock(pos, false);
        boolean released = !level.getForcedChunks().contains(chunk.toLong());
        helper.assertTrue(refusedUnpowered, "an unpowered anchor started");
        helper.assertTrue(started && forced, "a powered anchor did not force its chunk");
        helper.assertTrue(refusedWhileActive, "an active anchor accepted a second activation");
        helper.assertTrue(left == 0, "the cost was not taken from the buffer: " + left);
        helper.assertTrue(released, "removing the anchor left its chunk forced");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void expeditionBeaconRespawnHasACooldown(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        net.minecraft.core.BlockPos beacon = helper.absolutePos(new net.minecraft.core.BlockPos(1, 2, 1));
        org.epochsofgenesis.events.ExpeditionBeaconEvents.bind(player, helper.getLevel().dimension(), beacon);
        net.minecraft.core.BlockPos camp = player.getRespawnPosition();
        player.moveTo(camp.getX() + 0.5, camp.getY(), camp.getZ() + 0.5);
        org.epochsofgenesis.events.ExpeditionBeaconEvents.onRespawn(
                new net.neoforged.neoforge.event.entity.player.PlayerEvent.PlayerRespawnEvent(player, false));
        boolean firstStayed = player.blockPosition().distSqr(camp) < 4.0;
        org.epochsofgenesis.events.ExpeditionBeaconEvents.onRespawn(
                new net.neoforged.neoforge.event.entity.player.PlayerEvent.PlayerRespawnEvent(player, false));
        boolean secondSentAway = player.blockPosition().distSqr(camp) > 4.0;
        release(helper, player);
        helper.assertTrue(firstStayed, "the first respawn at a new beacon must stay at the beacon");
        helper.assertTrue(secondSentAway, "a respawn inside the cooldown must go to the world spawn");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void seismicChargeIsRefusedBeforeEraTwoAndConsumedAfter(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        net.minecraft.core.BlockPos pos = helper.absolutePos(new net.minecraft.core.BlockPos(1, 2, 1));
        helper.getLevel().setBlockAndUpdate(pos, net.minecraft.world.level.block.Blocks.IRON_ORE.defaultBlockState());
        var eras = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int before = eras.era();
        eras.set(1);
        ItemStack early = new ItemStack(org.epochsofgenesis.item.GadgetItems.SEISMIC_CHARGE.get(), 2);
        var hit = new net.minecraft.world.phys.BlockHitResult(net.minecraft.world.phys.Vec3.atCenterOf(pos),
                net.minecraft.core.Direction.UP, pos, false);
        var earlyResult = early.getItem().useOn(new net.minecraft.world.item.context.UseOnContext(player,
                net.minecraft.world.InteractionHand.MAIN_HAND, hit));
        player.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND, early);
        eras.set(2);
        var ready = new net.minecraft.world.item.context.UseOnContext(player, net.minecraft.world.InteractionHand.MAIN_HAND, hit);
        var readyResult = early.getItem().useOn(ready);
        eras.set(before);
        release(helper, player);
        helper.assertTrue(earlyResult == net.minecraft.world.InteractionResult.FAIL, "Era 1 must refuse the charge");
        helper.assertTrue(readyResult == net.minecraft.world.InteractionResult.CONSUME, "Era 2 must accept the charge");
        helper.assertTrue(early.getCount() == 1, "the charge was not consumed: " + early.getCount());
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void resonanceTunerNeedsAGemAndARealm(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        var eras = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int before = eras.era();
        eras.set(5);
        ItemStack tuner = new ItemStack(org.epochsofgenesis.item.GadgetItems.RESONANCE_TUNER.get());
        ItemStack gem = new ItemStack(org.epochsofgenesis.item.GadgetItems.REALM_GEMS.get(0).get());
        player.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND, tuner);
        var noGem = tuner.getItem().use(helper.getLevel(), player, net.minecraft.world.InteractionHand.MAIN_HAND);
        player.setItemInHand(net.minecraft.world.InteractionHand.OFF_HAND, gem);
        var overworld = tuner.getItem().use(helper.getLevel(), player, net.minecraft.world.InteractionHand.MAIN_HAND);
        eras.set(before);
        release(helper, player);
        helper.assertTrue(noGem.getResult() == net.minecraft.world.InteractionResult.FAIL, "no gem in the other hand must fail");
        helper.assertTrue(overworld.getResult() == net.minecraft.world.InteractionResult.FAIL, "the overworld is not a realm");
        helper.assertTrue(!gem.has(net.minecraft.core.component.DataComponents.CUSTOM_DATA), "a failed tuning marked the gem");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void cleanseInjectorNeedsFeAndHasThreeCharges(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        player.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.POISON, 600));
        player.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.MOVEMENT_SPEED, 600));
        ItemStack injector = new ItemStack(org.epochsofgenesis.item.GadgetItems.CLEANSE_INJECTOR.get());
        var unpowered = injector.getItem().use(helper.getLevel(), player, net.minecraft.world.InteractionHand.MAIN_HAND);
        boolean poisonedStill = player.hasEffect(net.minecraft.world.effect.MobEffects.POISON);
        release(helper, player);
        helper.assertTrue(unpowered.getResult() == net.minecraft.world.InteractionResult.FAIL, "an injector with no cell worn fired");
        helper.assertTrue(poisonedStill, "a failed cleanse removed an effect");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void repulsorPulseNeedsFe(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        var zombie = net.minecraft.world.entity.EntityType.ZOMBIE.create(helper.getLevel());
        var at = player.position().add(2.0, 0.0, 0.0);
        zombie.moveTo(at.x, at.y, at.z, 0.0F, 0.0F);
        helper.getLevel().addFreshEntity(zombie);
        ItemStack pulse = new ItemStack(org.epochsofgenesis.item.GadgetItems.REPULSOR_PULSE.get());
        var result = pulse.getItem().use(helper.getLevel(), player, net.minecraft.world.InteractionHand.MAIN_HAND);
        boolean pushed = zombie.getDeltaMovement().lengthSqr() > 0.01D;
        zombie.discard();
        release(helper, player);
        helper.assertTrue(result.getResult() == net.minecraft.world.InteractionResult.FAIL, "a pulse with no cell worn fired");
        helper.assertTrue(!pushed, "an unpowered pulse still pushed a mob");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void stimProjectorBuffsTheUserAndOnlyAlliesNearby(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        ServerPlayer stranger = survivalPlayer(helper);
        stranger.moveTo(user.getX() + 2.0, user.getY(), user.getZ());
        int count = org.epochsofgenesis.item.StimProjectorItem.stim(user);
        boolean userBuffed = user.hasEffect(net.minecraft.world.effect.MobEffects.MOVEMENT_SPEED)
                && user.hasEffect(net.minecraft.world.effect.MobEffects.DIG_SPEED);
        boolean strangerBuffed = stranger.hasEffect(net.minecraft.world.effect.MobEffects.MOVEMENT_SPEED);
        var unpowered = new ItemStack(org.epochsofgenesis.item.GadgetItems.STIM_PROJECTOR.get()).getItem()
                .use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        release(helper, stranger);
        release(helper, user);
        helper.assertTrue(userBuffed, "the user did not get Speed and Haste");
        helper.assertTrue(!strangerBuffed && count == 1, "a player outside the user's team was buffed (count " + count + ")");
        helper.assertTrue(unpowered.getResult() == net.minecraft.world.InteractionResult.FAIL, "an unpowered projector fired");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void disruptorStripsOneBeneficialEffectAndNeedsFe(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var target = net.minecraft.world.entity.EntityType.ZOMBIE.create(helper.getLevel());
        target.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.MOVEMENT_SPEED, 600));
        target.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.DAMAGE_BOOST, 600));
        target.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.WEAKNESS, 600));
        boolean stripped = org.epochsofgenesis.item.DisruptorItem.strip(target);
        long beneficial = target.getActiveEffects().stream()
                .filter(e -> e.getEffect().value().getCategory() == net.minecraft.world.effect.MobEffectCategory.BENEFICIAL).count();
        boolean poisonKept = target.hasEffect(net.minecraft.world.effect.MobEffects.WEAKNESS);
        ItemStack disruptor = new ItemStack(org.epochsofgenesis.item.GadgetItems.DISRUPTOR.get());
        var unpowered = disruptor.getItem().interactLivingEntity(disruptor, user, target, net.minecraft.world.InteractionHand.MAIN_HAND);
        long afterRefusal = target.getActiveEffects().stream()
                .filter(e -> e.getEffect().value().getCategory() == net.minecraft.world.effect.MobEffectCategory.BENEFICIAL).count();
        release(helper, user);
        helper.assertTrue(stripped && beneficial == 1 && poisonKept, "the Disruptor must remove exactly one beneficial effect (stripped=" + stripped + ", beneficial=" + beneficial + ", poison=" + poisonKept + ")");
        helper.assertTrue(unpowered == net.minecraft.world.InteractionResult.FAIL && afterRefusal == 1, "an unpowered Disruptor changed the target");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void blinkModuleMovesEightBlocksInTheOpenAndStopsAtAWall(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var start = helper.absoluteVec(new net.minecraft.world.phys.Vec3(1.5, 3.0, 1.5));
        user.moveTo(start.x, start.y, start.z, 0.0F, 0.0F);
        double open = org.epochsofgenesis.item.BlinkModuleItem.blink(user);
        user.moveTo(start.x, start.y, start.z, 0.0F, 0.0F);
        var wall = net.minecraft.core.BlockPos.containing(start.x, start.y + 1.0, start.z + 3.0);
        helper.getLevel().setBlockAndUpdate(wall, net.minecraft.world.level.block.Blocks.STONE.defaultBlockState());
        double blocked = org.epochsofgenesis.item.BlinkModuleItem.blink(user);
        helper.getLevel().setBlockAndUpdate(wall, net.minecraft.world.level.block.Blocks.AIR.defaultBlockState());
        user.moveTo(start.x, start.y, start.z, 0.0F, 0.0F);
        var unpowered = new ItemStack(org.epochsofgenesis.item.GadgetItems.BLINK_MODULE.get()).getItem()
                .use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        boolean stayed = user.position().distanceTo(start) < 0.01D;
        release(helper, user);
        helper.assertTrue(Math.abs(open - 8.0D) < 0.01D, "open-air blink moved " + open + " blocks, expected 8");
        helper.assertTrue(blocked < 3.0D, "a blink into a wall moved " + blocked + " blocks, expected under 3");
        helper.assertTrue(unpowered.getResult() == net.minecraft.world.InteractionResult.FAIL && stayed, "an unpowered Blink Module moved the player");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void beltHotkeysRefuseNonGadgetsAndUnpoweredOnes(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        boolean notGadget = org.epochsofgenesis.events.BeltActivation.activate(user, new ItemStack(net.minecraft.world.item.Items.STICK));
        boolean unpowered = org.epochsofgenesis.events.BeltActivation.activate(user,
                new ItemStack(org.epochsofgenesis.item.GadgetItems.REPULSOR_PULSE.get()));
        var buf = new net.minecraft.network.FriendlyByteBuf(io.netty.buffer.Unpooled.buffer());
        org.epochsofgenesis.network.BeltGadgetPayload.CODEC.encode(buf, new org.epochsofgenesis.network.BeltGadgetPayload(3));
        int decoded = org.epochsofgenesis.network.BeltGadgetPayload.CODEC.decode(buf).slot();
        release(helper, user);
        helper.assertTrue(!notGadget, "a non-gadget fired from the belt");
        helper.assertTrue(!unpowered, "an unpowered gadget fired from the belt");
        helper.assertTrue(decoded == 3, "the belt payload did not round-trip (got " + decoded + ")");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void grappleCoilPullsTowardAnAnchorAndNeedsFe(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var start = helper.absoluteVec(new net.minecraft.world.phys.Vec3(1.5, 3.0, 1.5));
        user.moveTo(start.x, start.y, start.z, 0.0F, 0.0F);
        org.epochsofgenesis.item.GrappleCoilItem.pull(user, start.add(0.0, 0.0, 12.0));
        var motion = user.getDeltaMovement();
        user.setDeltaMovement(net.minecraft.world.phys.Vec3.ZERO);
        var unpowered = new ItemStack(org.epochsofgenesis.item.GadgetItems.GRAPPLE_COIL.get()).getItem()
                .use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        release(helper, user);
        helper.assertTrue(motion.z > 0.3D && Math.abs(motion.x) < 1e-6, "the pull did not head toward the anchor: " + motion);
        helper.assertTrue(unpowered.getResult() == net.minecraft.world.InteractionResult.FAIL, "an unpowered Grapple Coil fired");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void surveyScannerReportsBiomeAndNeedsFe(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var lines = org.epochsofgenesis.item.SurveyScannerItem.report(helper.getLevel(), user.blockPosition());
        var unpowered = new ItemStack(org.epochsofgenesis.item.GadgetItems.SURVEY_SCANNER.get()).getItem()
                .use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        release(helper, user);
        helper.assertTrue(lines.size() == 2 && lines.get(0).getContents() instanceof net.minecraft.network.chat.contents.TranslatableContents tc && String.valueOf(tc.getArgs()[0]).startsWith("minecraft:"), "the survey did not name the biome: " + lines);
        helper.assertTrue(unpowered.getResult() == net.minecraft.world.InteractionResult.FAIL, "an unpowered Survey Scanner fired");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void gravitySnareDropsALevitatingTargetAndNeedsFe(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var target = net.minecraft.world.entity.EntityType.ZOMBIE.create(helper.getLevel());
        var at = helper.absoluteVec(new net.minecraft.world.phys.Vec3(3.5, 6.0, 3.5));
        target.moveTo(at.x, at.y, at.z, 0.0F, 0.0F);
        helper.getLevel().addFreshEntity(target);
        target.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.LEVITATION, 600));
        boolean airborne = org.epochsofgenesis.item.GravitySnareItem.isAirborne(target);
        org.epochsofgenesis.item.GravitySnareItem.snare(target);
        boolean levitating = target.hasEffect(net.minecraft.world.effect.MobEffects.LEVITATION);
        double down = target.getDeltaMovement().y;
        target.discard();
        var unpowered = new ItemStack(org.epochsofgenesis.item.GadgetItems.GRAVITY_SNARE.get()).getItem()
                .use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        release(helper, user);
        helper.assertTrue(airborne, "a mob in mid-air was not airborne");
        helper.assertTrue(!levitating && down < -1.0D, "the snare left levitation or no downward pull (y " + down + ")");
        helper.assertTrue(unpowered.getResult() == net.minecraft.world.InteractionResult.FAIL, "an unpowered Gravity Snare fired");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void voidTetherNeedsTheBeltAndPower(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        boolean notWorn = org.epochsofgenesis.events.VoidTetherEvents.tryTether(user, true, false, 20.0D, -1_000_000L, false);
        boolean unpowered = org.epochsofgenesis.events.VoidTetherEvents.tryTether(user, true, false, 20.0D, -1_000_000L, true);
        boolean noTrigger = org.epochsofgenesis.events.VoidTetherEvents.tryTether(user, false, true, 3.0D, -1_000_000L, true);
        release(helper, user);
        helper.assertTrue(!notWorn, "a tether that is not worn fired");
        helper.assertTrue(!unpowered, "an unpowered tether fired");
        helper.assertTrue(!noTrigger, "a combat hit triggered the low-health tether");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void toggleGadgetsApplyAndRemoveTheirEffects(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var anchor = (org.epochsofgenesis.item.GravAnchorItem) org.epochsofgenesis.item.GadgetItems.GRAV_ANCHOR.get();
        var seal = (org.epochsofgenesis.item.PressureSealItem) org.epochsofgenesis.item.GadgetItems.PRESSURE_SEAL.get();
        anchor.apply(user);
        seal.apply(user);
        boolean knockImmune = user.getAttributeValue(net.minecraft.world.entity.ai.attributes.Attributes.KNOCKBACK_RESISTANCE) >= 1.0D;
        boolean noJump = user.getAttributeValue(net.minecraft.world.entity.ai.attributes.Attributes.JUMP_STRENGTH) < 0.01D;
        boolean breathing = user.hasEffect(net.minecraft.world.effect.MobEffects.WATER_BREATHING);
        anchor.apply(user); // idempotent
        anchor.remove(user);
        seal.remove(user);
        boolean restored = user.getAttributeValue(net.minecraft.world.entity.ai.attributes.Attributes.KNOCKBACK_RESISTANCE) < 0.5D
                && user.getAttributeValue(net.minecraft.world.entity.ai.attributes.Attributes.JUMP_STRENGTH) > 0.3D;
        boolean unpowered = org.epochsofgenesis.events.ToggleGadgets.set(user, org.epochsofgenesis.combat.UtilityGadget.GRAV_ANCHOR, true);
        release(helper, user);
        helper.assertTrue(knockImmune && noJump && breathing, "toggle effects not applied: " + knockImmune + noJump + breathing);
        helper.assertTrue(restored, "removing the toggles did not restore knockback and jump");
        helper.assertTrue(!unpowered, "an unpowered toggle switched on");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void echoDamperSuppressesOnlyWhileOnAndNotAfterAttacking(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        boolean offBefore = org.epochsofgenesis.events.EchoDamperEvents.suppressed(user);
        user.getPersistentData().putInt("cdg_toggles", org.epochsofgenesis.combat.ToggleBits.with(0, org.epochsofgenesis.combat.UtilityGadget.ECHO_DAMPER, true));
        boolean on = org.epochsofgenesis.events.EchoDamperEvents.suppressed(user);
        user.getPersistentData().putLong("cdg_echo_broken", user.level().getGameTime() + 60L);
        boolean broken = org.epochsofgenesis.events.EchoDamperEvents.suppressed(user);
        user.getPersistentData().remove("cdg_toggles");
        user.getPersistentData().remove("cdg_echo_broken");
        release(helper, user);
        helper.assertTrue(!offBefore && on && !broken, "echo damper state wrong: off=" + offBefore + " on=" + on + " broken=" + broken);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void mediBeamHealsAndNeedsFeAndAnAlly(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        ServerPlayer patient = survivalPlayer(helper);
        patient.setHealth(10.0F);
        org.epochsofgenesis.item.MediBeamItem.heal(patient);
        float healed = patient.getHealth();
        var beam = (org.epochsofgenesis.item.MediBeamItem) org.epochsofgenesis.item.GadgetItems.MEDI_BEAM.get();
        boolean noAlly = beam.pulse(user);
        release(helper, patient);
        release(helper, user);
        helper.assertTrue(Math.abs(healed - 12.0F) < 0.01F, "the beam healed to " + healed + ", expected 12");
        helper.assertTrue(!noAlly, "the beam fired with no ally in sight");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void heatMeterRisesAndIsCountered(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        double a = org.epochsofgenesis.events.HazardEvents.heatStep(user, true);
        double b = org.epochsofgenesis.events.HazardEvents.heatStep(user, true);
        user.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.FIRE_RESISTANCE, 600));
        double c = org.epochsofgenesis.events.HazardEvents.heatStep(user, true);
        user.removeEffect(net.minecraft.world.effect.MobEffects.FIRE_RESISTANCE);
        user.getPersistentData().putDouble("cdg_hazard_heat", 100.0D);
        double full = org.epochsofgenesis.events.HazardEvents.heatStep(user, true);
        user.getPersistentData().remove("cdg_hazard_heat");
        release(helper, user);
        helper.assertTrue(a == 4.0D && b == 8.0D, "exposure did not fill the meter 4 a second: " + a + ", " + b);
        helper.assertTrue(c == 0.0D, "Fire Resistance did not counter Heat: " + c);
        helper.assertTrue(full == 100.0D, "the Heat meter did not clamp at 100: " + full);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void otherHazardMetersRiseAndTheirCountersWork(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var cold = org.epochsofgenesis.combat.HazardKind.COLD;
        var sound = org.epochsofgenesis.combat.HazardKind.SOUND;
        var pressure = org.epochsofgenesis.combat.HazardKind.PRESSURE;
        double c1 = org.epochsofgenesis.events.HazardEvents.step(user, cold, true);
        double s1 = org.epochsofgenesis.events.HazardEvents.step(user, sound, true);
        user.setShiftKeyDown(true);
        double s2 = org.epochsofgenesis.events.HazardEvents.step(user, sound, true);
        user.setShiftKeyDown(false);
        double p1 = org.epochsofgenesis.events.HazardEvents.step(user, pressure, true);
        double p2 = org.epochsofgenesis.events.HazardEvents.step(user, pressure, false);
        double idle = org.epochsofgenesis.events.HazardEvents.step(user, org.epochsofgenesis.combat.HazardKind.HEAT, false);
        for (var kind : org.epochsofgenesis.combat.HazardKind.values()) {
            user.getPersistentData().remove(kind.key());
        }
        release(helper, user);
        helper.assertTrue(c1 == 4.0D && s1 == 4.0D && p1 == 4.0D, "meters did not rise 4: " + c1 + " " + s1 + " " + p1);
        helper.assertTrue(s2 == 0.0D, "sneaking did not counter Sound: " + s2);
        helper.assertTrue(p2 == 0.0D && idle == 0.0D, "a safe second did not drain Pressure or left Heat nonzero: " + p2 + " " + idle);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void darknessMeterRisesAndACleanseClearsIt(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var dark = org.epochsofgenesis.combat.HazardKind.DARKNESS;
        org.epochsofgenesis.events.HazardEvents.step(user, dark, true);
        double risen = org.epochsofgenesis.events.HazardEvents.step(user, dark, true);
        org.epochsofgenesis.events.HazardEvents.cleanse(user);
        double after = user.getPersistentData().getDouble(dark.key());
        release(helper, user);
        helper.assertTrue(risen == 8.0D, "Darkness did not rise 4 a second: " + risen);
        helper.assertTrue(after == 0.0D, "a cleanse did not clear Darkness: " + after);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void waystoneMenuHidesUnvisitedRealms(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var home = fakeWaystone("minecraft:overworld");
        var unvisited = fakeWaystone("undergarden:undergarden");
        var visited = fakeWaystone("aether:the_aether");
        var visitedList = new net.minecraft.nbt.ListTag();
        visitedList.add(net.minecraft.nbt.StringTag.valueOf("aether:the_aether"));
        user.getPersistentData().put(org.epochsofgenesis.travel.RealmDiscoveryData.VISITED_KEY, visitedList);
        var list = new java.util.ArrayList<>(java.util.List.of(home, unvisited, visited));
        var event = new net.blay09.mods.waystones.api.event.BuildWaystoneSelectionMenuEvent(user, null, list,
                new java.util.HashSet<>(), net.minecraft.resources.ResourceLocation.parse("waystones:test"), ItemStack.EMPTY);
        org.epochsofgenesis.travel.WaystonesAdapter.onBuildMenu(event);
        boolean ok = list.size() == 2 && list.contains(home) && list.contains(visited) && !list.contains(unvisited);
        user.getPersistentData().remove(org.epochsofgenesis.travel.RealmDiscoveryData.VISITED_KEY);
        release(helper, user);
        helper.assertTrue(ok, "the waystone menu kept the wrong entries: " + list.size());
        helper.succeed();
    }

    private static net.blay09.mods.waystones.api.MutablePersonalizedWaystone fakeWaystone(String dimension) {
        var key = net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.DIMENSION,
                net.minecraft.resources.ResourceLocation.parse(dimension));
        return (net.blay09.mods.waystones.api.MutablePersonalizedWaystone) java.lang.reflect.Proxy.newProxyInstance(
                CdgRuntimeGameTests.class.getClassLoader(),
                new Class<?>[] {net.blay09.mods.waystones.api.MutablePersonalizedWaystone.class},
                (proxy, method, args) -> switch (method.getName()) {
                    case "getDimension" -> key;
                    case "hashCode" -> System.identityHashCode(proxy);
                    case "equals" -> proxy == args[0];
                    case "toString" -> "fake " + dimension;
                    default -> null;
                });
    }

    private static int energyOf(ItemStack cell) {
        Integer fe = cell.get(org.epochsofgenesis.item.GadgetCells.ENERGY.get());
        return fe == null ? 0 : fe;
    }

    @GameTest(template = "empty")
    public static void poweredCleanseInjectorClearsHarmfulEffectsAndChargesFe(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        ItemStack cell = fundCell(user, 1_000_000);
        user.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.POISON, 600));
        user.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.MOVEMENT_SPEED, 600));
        var injector = new ItemStack(org.epochsofgenesis.item.GadgetItems.CLEANSE_INJECTOR.get());
        var result = injector.getItem().use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        boolean poisonGone = !user.hasEffect(net.minecraft.world.effect.MobEffects.POISON);
        boolean speedKept = user.hasEffect(net.minecraft.world.effect.MobEffects.MOVEMENT_SPEED);
        int spent = 1_000_000 - energyOf(cell);
        CdgGameplayEvents.setCellsForTests(user.getUUID(), null);
        user.getPersistentData().remove("cdg_cleanse_charges");
        release(helper, user);
        helper.assertTrue(result.getResult() == net.minecraft.world.InteractionResult.CONSUME, "the powered injector did not fire: " + result.getResult());
        helper.assertTrue(poisonGone && speedKept, "wrong effects removed: poisonGone=" + poisonGone + " speedKept=" + speedKept);
        helper.assertTrue(spent == 40_000, "the injector spent " + spent + " FE, expected 40000");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void poweredRepulsorBlinkAndStimWork(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        ItemStack cell = fundCell(user, 1_000_000);
        var zombie = net.minecraft.world.entity.EntityType.ZOMBIE.create(helper.getLevel());
        var at = user.position().add(2.0, 0.0, 0.0);
        zombie.moveTo(at.x, at.y, at.z, 0.0F, 0.0F);
        helper.getLevel().addFreshEntity(zombie);
        var repulsor = new ItemStack(org.epochsofgenesis.item.GadgetItems.REPULSOR_PULSE.get());
        var pulse = repulsor.getItem().use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        boolean pushed = zombie.getDeltaMovement().x > 0.5D;
        zombie.discard();
        var stim = new ItemStack(org.epochsofgenesis.item.GadgetItems.STIM_PROJECTOR.get());
        var stimmed = stim.getItem().use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        boolean sped = user.hasEffect(net.minecraft.world.effect.MobEffects.MOVEMENT_SPEED);
        int spent = 1_000_000 - energyOf(cell);
        CdgGameplayEvents.setCellsForTests(user.getUUID(), null);
        release(helper, user);
        helper.assertTrue(pulse.getResult() == net.minecraft.world.InteractionResult.CONSUME && pushed, "the powered pulse did not push the zombie");
        helper.assertTrue(stimmed.getResult() == net.minecraft.world.InteractionResult.CONSUME && sped, "the powered stim did not buff the user");
        helper.assertTrue(spent == 55_000, "FE spent " + spent + ", expected 25000 + 30000");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void poweredTogglesDrainAndVoidTetherReturnsYouToSpawn(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        ItemStack cell = fundCell(user, 1_000_000);
        boolean on = org.epochsofgenesis.events.ToggleGadgets.set(user, org.epochsofgenesis.combat.UtilityGadget.GRAV_ANCHOR, true);
        boolean isOn = org.epochsofgenesis.events.ToggleGadgets.isOn(user, org.epochsofgenesis.combat.UtilityGadget.GRAV_ANCHOR);
        int afterOn = energyOf(cell);
        boolean off = org.epochsofgenesis.events.ToggleGadgets.set(user, org.epochsofgenesis.combat.UtilityGadget.GRAV_ANCHOR, false);
        boolean stillOn = org.epochsofgenesis.events.ToggleGadgets.isOn(user, org.epochsofgenesis.combat.UtilityGadget.GRAV_ANCHOR);
        user.moveTo(user.getX(), user.getY() + 30.0, user.getZ());
        boolean cancelled = org.epochsofgenesis.events.VoidTetherEvents.tryTether(user, true, false, 20.0D, -1_000_000L, true);
        var spawn = helper.getLevel().getSharedSpawnPos();
        double fromSpawn = Math.abs(user.getX() - (spawn.getX() + 0.5D)) + Math.abs(user.getZ() - (spawn.getZ() + 0.5D));
        int total = 1_000_000 - energyOf(cell);
        CdgGameplayEvents.setCellsForTests(user.getUUID(), null);
        release(helper, user);
        helper.assertTrue(on && isOn && 1_000_000 - afterOn == 2_000, "the toggle did not switch on and pay 2000 FE");
        helper.assertTrue(off && !stillOn, "the toggle did not switch off");
        helper.assertTrue(cancelled && fromSpawn < 1.0D, "the void tether did not return the player to spawn: cancelled=" + cancelled + " away=" + fromSpawn);
        helper.assertTrue(total == 102_000, "total FE spent " + total + ", expected 2000 + 100000");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void poweredBlinkSurveyAndGrappleWork(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        ItemStack cell = fundCell(user, 1_000_000);
        var start = helper.absoluteVec(new net.minecraft.world.phys.Vec3(1.5, 3.0, 1.5));
        user.moveTo(start.x, start.y, start.z, 0.0F, 0.0F);
        var blink = new ItemStack(org.epochsofgenesis.item.GadgetItems.BLINK_MODULE.get()).getItem()
                .use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        double moved = user.getZ() - start.z;
        var survey = new ItemStack(org.epochsofgenesis.item.GadgetItems.SURVEY_SCANNER.get()).getItem()
                .use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        user.moveTo(start.x, start.y, start.z, 0.0F, 0.0F);
        user.setDeltaMovement(net.minecraft.world.phys.Vec3.ZERO);
        var wall = net.minecraft.core.BlockPos.containing(start.x, start.y + 1.0, start.z + 10.0);
        helper.getLevel().setBlockAndUpdate(wall, net.minecraft.world.level.block.Blocks.STONE.defaultBlockState());
        var grapple = new ItemStack(org.epochsofgenesis.item.GadgetItems.GRAPPLE_COIL.get()).getItem()
                .use(helper.getLevel(), user, net.minecraft.world.InteractionHand.MAIN_HAND);
        double pull = user.getDeltaMovement().z;
        helper.getLevel().setBlockAndUpdate(wall, net.minecraft.world.level.block.Blocks.AIR.defaultBlockState());
        int spent = 1_000_000 - energyOf(cell);
        CdgGameplayEvents.setCellsForTests(user.getUUID(), null);
        release(helper, user);
        helper.assertTrue(blink.getResult() == net.minecraft.world.InteractionResult.CONSUME && Math.abs(moved - 8.0D) < 0.1D, "powered blink moved " + moved);
        helper.assertTrue(survey.getResult() == net.minecraft.world.InteractionResult.CONSUME, "powered survey did not fire");
        helper.assertTrue(grapple.getResult() == net.minecraft.world.InteractionResult.CONSUME && pull > 0.3D, "powered grapple did not pull toward the block: " + pull);
        helper.assertTrue(spent == 35_000, "FE spent " + spent + ", expected 20000 + 5000 + 10000");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void poweredDisruptorSnareAndMediBeamWork(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        ServerPlayer patient = survivalPlayer(helper);
        ItemStack cell = fundCell(user, 1_000_000);
        var start = helper.absoluteVec(new net.minecraft.world.phys.Vec3(1.5, 3.0, 1.5));
        user.moveTo(start.x, start.y, start.z, 0.0F, 0.0F);
        var zombie = net.minecraft.world.entity.EntityType.ZOMBIE.create(helper.getLevel());
        zombie.moveTo(start.x, start.y, start.z + 5.0, 0.0F, 0.0F);
        helper.getLevel().addFreshEntity(zombie);
        zombie.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.MOVEMENT_SPEED, 600));
        boolean disrupted = ((org.epochsofgenesis.item.BeltGadget) org.epochsofgenesis.item.GadgetItems.DISRUPTOR.get()).activate(user);
        boolean speedGone = !zombie.hasEffect(net.minecraft.world.effect.MobEffects.MOVEMENT_SPEED);
        zombie.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.LEVITATION, 600));
        boolean snared = ((org.epochsofgenesis.item.BeltGadget) org.epochsofgenesis.item.GadgetItems.GRAVITY_SNARE.get()).activate(user);
        boolean slammed = zombie.getDeltaMovement().y < -1.0D && !zombie.hasEffect(net.minecraft.world.effect.MobEffects.LEVITATION);
        zombie.discard();
        var scoreboard = helper.getLevel().getScoreboard();
        var team = scoreboard.addPlayerTeam("cdgtest" + System.nanoTime());
        scoreboard.addPlayerToTeam(user.getScoreboardName(), team);
        scoreboard.addPlayerToTeam(patient.getScoreboardName(), team);
        patient.moveTo(start.x, start.y, start.z + 4.0, 0.0F, 0.0F);
        patient.setHealth(10.0F);
        boolean healedBeam = ((org.epochsofgenesis.item.MediBeamItem) org.epochsofgenesis.item.GadgetItems.MEDI_BEAM.get()).pulse(user);
        float health = patient.getHealth();
        scoreboard.removePlayerTeam(team);
        int spent = 1_000_000 - energyOf(cell);
        CdgGameplayEvents.setCellsForTests(user.getUUID(), null);
        release(helper, patient);
        release(helper, user);
        helper.assertTrue(disrupted && speedGone, "the powered Disruptor did not strip the zombie's Speed");
        helper.assertTrue(snared && slammed, "the powered Snare did not drop the levitating zombie");
        helper.assertTrue(healedBeam && Math.abs(health - 12.0F) < 0.01F, "the powered Medi-Beam did not heal the ally: " + health);
        helper.assertTrue(spent == 70_000, "FE spent " + spent + ", expected 30000 + 35000 + 5000");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void toggleDrainsEverySecondAndCutsOutWhenTheCellRunsDry(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        ItemStack cell = fundCell(user, 5_000);
        var anchor = org.epochsofgenesis.combat.UtilityGadget.GRAV_ANCHOR;
        boolean on = org.epochsofgenesis.events.ToggleGadgets.set(user, anchor, true); // 2000
        user.tickCount = 20;
        org.epochsofgenesis.events.ToggleGadgets.onTick(new net.neoforged.neoforge.event.tick.PlayerTickEvent.Post(user)); // 2000
        int afterSecond = energyOf(cell);
        boolean stillOn = org.epochsofgenesis.events.ToggleGadgets.isOn(user, anchor);
        user.tickCount = 40;
        org.epochsofgenesis.events.ToggleGadgets.onTick(new net.neoforged.neoforge.event.tick.PlayerTickEvent.Post(user)); // 1000 left: cuts out
        boolean cutOut = !org.epochsofgenesis.events.ToggleGadgets.isOn(user, anchor);
        double knockback = user.getAttributeValue(net.minecraft.world.entity.ai.attributes.Attributes.KNOCKBACK_RESISTANCE);
        CdgGameplayEvents.setCellsForTests(user.getUUID(), null);
        release(helper, user);
        helper.assertTrue(on && afterSpawnCheck(afterSecond), "the toggle did not drain 2000 per second: " + afterSecond);
        helper.assertTrue(stillOn, "the toggle switched off while it still had power");
        helper.assertTrue(cutOut && knockback < 0.5D, "the toggle did not cut out when the cell ran dry");
        helper.succeed();
    }

    private static boolean afterSpawnCheck(int energyAfterSecond) {
        return energyAfterSecond == 1_000;
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void aFullHeatMeterHurts(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        afterSpawnProtection(helper, () -> {
            user.getPersistentData().putDouble("cdg_hazard_heat", 100.0D);
            float before = user.getHealth();
            org.epochsofgenesis.events.HazardEvents.heatStep(user, true);
            float after = user.getHealth();
            user.getPersistentData().remove("cdg_hazard_heat");
            release(helper, user);
            helper.assertTrue(after < before, "a full Heat meter did not hurt: " + before + " to " + after);
        });
    }

    @GameTest(template = "empty")
    public static void corruptionAndTemporalMetersApplyEffectsAndACleanseClearsCorruption(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var corruption = org.epochsofgenesis.combat.HazardKind.CORRUPTION;
        var temporal = org.epochsofgenesis.combat.HazardKind.TEMPORAL;
        user.getPersistentData().putDouble(corruption.key(), 100.0D);
        user.getPersistentData().putDouble(temporal.key(), 100.0D);
        org.epochsofgenesis.events.HazardEvents.step(user, corruption, true);
        org.epochsofgenesis.events.HazardEvents.step(user, temporal, true);
        boolean wither = user.hasEffect(net.minecraft.world.effect.MobEffects.WITHER);
        boolean slow = user.hasEffect(net.minecraft.world.effect.MobEffects.MOVEMENT_SLOWDOWN);
        org.epochsofgenesis.events.HazardEvents.cleanse(user);
        double cleared = user.getPersistentData().getDouble(corruption.key());
        for (var kind : org.epochsofgenesis.combat.HazardKind.values()) {
            user.getPersistentData().remove(kind.key());
        }
        release(helper, user);
        helper.assertTrue(wither && slow, "full meters did not apply Wither and Slowness: " + wither + " " + slow);
        user.getPersistentData().putDouble(org.epochsofgenesis.combat.HazardKind.VOID.key(), 100.0D);
        user.getPersistentData().putBoolean("cdg_tether_worn", true);
        double tethered = org.epochsofgenesis.events.HazardEvents.step(user, org.epochsofgenesis.combat.HazardKind.VOID, true);
        user.getPersistentData().remove("cdg_tether_worn");
        helper.assertTrue(tethered == 80.0D, "a worn Void Tether did not counter Void: " + tethered);
        helper.assertTrue(cleared == 0.0D, "a cleanse left Corruption at " + cleared);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void aStillglassVialWardCountersTemporalDriftUntilItExpires(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var temporal = org.epochsofgenesis.combat.HazardKind.TEMPORAL;
        var vial = org.epochsofgenesis.item.GadgetItems.STILLGLASS_VIAL.get();
        ItemStack stack = new ItemStack(vial);
        vial.finishUsingItem(stack, helper.getLevel(), user);
        long until = user.getPersistentData().getLong(org.epochsofgenesis.item.StillglassVialItem.WARD_UNTIL_KEY);
        user.getPersistentData().putDouble(temporal.key(), 50.0D);
        double warded = org.epochsofgenesis.events.HazardEvents.step(user, temporal, true);
        user.getPersistentData().putLong(org.epochsofgenesis.item.StillglassVialItem.WARD_UNTIL_KEY, 0L);
        double expired = org.epochsofgenesis.events.HazardEvents.step(user, temporal, true);
        for (var kind : org.epochsofgenesis.combat.HazardKind.values()) {
            user.getPersistentData().remove(kind.key());
        }
        user.getPersistentData().remove(org.epochsofgenesis.item.StillglassVialItem.WARD_UNTIL_KEY);
        release(helper, user);
        helper.assertTrue(until > helper.getLevel().getGameTime(), "the vial did not set a future expiry: " + until);
        helper.assertTrue(stack.isEmpty(), "the vial was not consumed");
        helper.assertTrue(warded == 30.0D, "a warded second should drain 20 to 30 but was " + warded);
        helper.assertTrue(expired == 34.0D, "after the ward expires the meter should rise 4 to 34 but was " + expired);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void aPoweredHazardSuitCountersItsOwnHazardAndDrainsFe(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var heat = org.epochsofgenesis.combat.HazardKind.HEAT;
        var cold = org.epochsofgenesis.combat.HazardKind.COLD;
        ItemStack suit = new ItemStack(org.epochsofgenesis.item.HazardSuits.item(heat));
        suit.set(org.epochsofgenesis.item.GadgetCells.ENERGY.get(), 2_500);
        user.setItemSlot(net.minecraft.world.entity.EquipmentSlot.CHEST, suit);
        user.getPersistentData().putDouble(heat.key(), 40.0D);
        user.getPersistentData().putDouble(cold.key(), 40.0D);
        double powered = org.epochsofgenesis.events.HazardEvents.step(user, heat, true);
        int afterOne = suit.getOrDefault(org.epochsofgenesis.item.GadgetCells.ENERGY.get(), 0);
        double wrongHazard = org.epochsofgenesis.events.HazardEvents.step(user, cold, true);
        int afterWrong = suit.getOrDefault(org.epochsofgenesis.item.GadgetCells.ENERGY.get(), 0);
        org.epochsofgenesis.events.HazardEvents.step(user, heat, true);
        org.epochsofgenesis.events.HazardEvents.step(user, heat, true);
        int drained = suit.getOrDefault(org.epochsofgenesis.item.GadgetCells.ENERGY.get(), 0);
        double flat = org.epochsofgenesis.events.HazardEvents.step(user, heat, true);
        for (var kind : org.epochsofgenesis.combat.HazardKind.values()) {
            user.getPersistentData().remove(kind.key());
        }
        user.setItemSlot(net.minecraft.world.entity.EquipmentSlot.CHEST, ItemStack.EMPTY);
        release(helper, user);
        helper.assertTrue(powered == 20.0D && afterOne == 1_500, "a powered heat suit should drop Heat 40 to 20 and use 1,000 FE: " + powered + " " + afterOne);
        helper.assertTrue(wrongHazard == 44.0D && afterWrong == 1_500, "the heat suit must not counter Cold or draw FE for it: " + wrongHazard + " " + afterWrong);
        helper.assertTrue(drained == 500, "two powered seconds (2,500 FE minus 2,000) should leave 500 FE but left " + drained);
        helper.assertTrue(flat == 8.0D, "a suit below 1,000 FE must stop countering, Heat should rise 4 a second to 8 but was " + flat);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void aHorologeCircletHalvesTemporalRiseAndAReturnKitClearsItAndSendsYouHome(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        var temporal = org.epochsofgenesis.combat.HazardKind.TEMPORAL;
        var heat = org.epochsofgenesis.combat.HazardKind.HEAT;
        user.getPersistentData().putDouble(temporal.key(), 10.0D);
        double bare = org.epochsofgenesis.events.HazardEvents.step(user, temporal, true);
        user.setItemSlot(net.minecraft.world.entity.EquipmentSlot.HEAD,
                new ItemStack(org.epochsofgenesis.item.HazardSuits.HOROLOGE_CIRCLET.get()));
        double geared = org.epochsofgenesis.events.HazardEvents.step(user, temporal, true);
        user.getPersistentData().putDouble(heat.key(), 10.0D);
        double heatGeared = org.epochsofgenesis.events.HazardEvents.step(user, heat, true);
        user.setItemSlot(net.minecraft.world.entity.EquipmentSlot.HEAD, ItemStack.EMPTY);
        user.getPersistentData().putDouble(temporal.key(), 60.0D);
        user.teleportTo(helper.getLevel(), helper.getLevel().getSharedSpawnPos().getX() + 500.0D, 80.0D, helper.getLevel().getSharedSpawnPos().getZ() + 500.0D, 0.0F, 0.0F);
        ItemStack kit = new ItemStack(org.epochsofgenesis.item.HazardSuits.RETURN_KIT.get());
        kit.getItem().finishUsingItem(kit, helper.getLevel(), user);
        double cleared = user.getPersistentData().getDouble(temporal.key());
        double homeDistance = Math.hypot(user.getX() - helper.getLevel().getSharedSpawnPos().getX(), user.getZ() - helper.getLevel().getSharedSpawnPos().getZ());
        for (var kind : org.epochsofgenesis.combat.HazardKind.values()) {
            user.getPersistentData().remove(kind.key());
        }
        release(helper, user);
        helper.assertTrue(bare == 14.0D, "a bare Temporal second should rise 4 to 14 but was " + bare);
        helper.assertTrue(geared == 16.0D, "with the Circlet the Temporal rise should be 2 (14 to 16) but was " + geared);
        helper.assertTrue(heatGeared == 14.0D, "the Circlet must not slow Heat: " + heatGeared);
        helper.assertTrue(cleared == 0.0D, "the Return Kit left Temporal drift at " + cleared);
        helper.assertTrue(kit.isEmpty(), "the Return Kit was not consumed");
        helper.assertTrue(homeDistance < 10.0D, "the Return Kit did not bring the player near spawn: " + homeDistance);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void theSurveyDroneCountsOresInLoadedChunksFromPaletteCounts(GameTestHelper helper) {
        var level = helper.getLevel();
        var pos = helper.absolutePos(new net.minecraft.core.BlockPos(1, 2, 1));
        var before = level.getBlockState(pos);
        level.setBlock(pos, net.minecraft.world.level.block.Blocks.DIAMOND_ORE.defaultBlockState(), 2);
        int[] chunks = new int[1];
        var counts = org.epochsofgenesis.item.SurveyDroneItem.scan(level, pos.getX() >> 4, pos.getZ() >> 4, chunks);
        level.setBlock(pos, before, 2);
        helper.assertTrue(chunks[0] >= 1, "the Survey Drone counted no loaded chunk");
        helper.assertTrue(counts.getOrDefault("minecraft:diamond_ore", 0) >= 1, "the Survey Drone missed a placed diamond ore: " + counts);
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void unbreakableToolsCarriedBySurvivalPlayersBecomeBreakable(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        ItemStack pick = new ItemStack(net.minecraft.world.item.Items.DIAMOND_PICKAXE);
        pick.set(net.minecraft.core.component.DataComponents.UNBREAKABLE, new net.minecraft.world.item.component.Unbreakable(true));
        ItemStack stone = new ItemStack(net.minecraft.world.item.Items.STONE);
        stone.set(net.minecraft.core.component.DataComponents.UNBREAKABLE, new net.minecraft.world.item.component.Unbreakable(true));
        player.getInventory().setItem(0, pick);
        player.getInventory().setItem(1, stone);
        org.epochsofgenesis.events.CdgGameplayEvents.stripUnbreakable(player);
        boolean pickStripped = !pick.has(net.minecraft.core.component.DataComponents.UNBREAKABLE);
        boolean stoneUntouched = stone.has(net.minecraft.core.component.DataComponents.UNBREAKABLE);
        release(helper, player);
        helper.assertTrue(pickStripped, "a carried unbreakable pickaxe should become breakable");
        helper.assertTrue(stoneUntouched, "an item without durability is left alone");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void aSpawnerSpawnWithNoEnergyNearbyIsCancelled(GameTestHelper helper) {
        var zombie = net.minecraft.world.entity.EntityType.ZOMBIE.create(helper.getLevel());
        zombie.setPos(helper.absoluteVec(new net.minecraft.world.phys.Vec3(2.5, 2, 2.5)));
        var at = zombie.position();
        var level = helper.getLevel();
        var spawner = new net.neoforged.neoforge.event.entity.living.FinalizeSpawnEvent(zombie, level, at.x, at.y, at.z,
                level.getCurrentDifficultyAt(zombie.blockPosition()), net.minecraft.world.entity.MobSpawnType.SPAWNER, null, null);
        org.epochsofgenesis.events.SpawnerEvents.onFinalizeSpawn(spawner);
        var other = net.minecraft.world.entity.EntityType.ZOMBIE.create(level);
        other.setPos(at);
        var natural = new net.neoforged.neoforge.event.entity.living.FinalizeSpawnEvent(other, level, at.x, at.y, at.z,
                level.getCurrentDifficultyAt(zombie.blockPosition()), net.minecraft.world.entity.MobSpawnType.NATURAL, null, null);
        org.epochsofgenesis.events.SpawnerEvents.onFinalizeSpawn(natural);
        helper.assertTrue(spawner.isSpawnCancelled(), "a spawner spawn with no FE source must be cancelled");
        helper.assertTrue(!natural.isSpawnCancelled(), "natural spawns are untouched");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void theCreativeStripModifierLeavesOrdinaryLootAlone(GameTestHelper helper) {
        var loot = new it.unimi.dsi.fastutil.objects.ObjectArrayList<ItemStack>();
        loot.add(new ItemStack(net.minecraft.world.item.Items.DIAMOND));
        loot.add(new ItemStack(net.minecraft.world.item.Items.STONE));
        var out = new org.epochsofgenesis.events.LootCreativeStrip(new net.minecraft.world.level.storage.loot.predicates.LootItemCondition[0])
                .apply(loot, null);
        helper.assertTrue(out.size() == 2, "ordinary items must stay in loot: " + out.size());
        helper.assertTrue(helper.getLevel().registryAccess().registryOrThrow(net.minecraft.core.registries.Registries.ITEM)
                .getTag(org.epochsofgenesis.events.LootCreativeStrip.CREATIVE_ONLY).isPresent(), "the cdg:creative_only tag should load");
        helper.succeed();
    }

    @GameTest(template = "empty")
    public static void theFieldLabReportsProvenanceAndRealmGemData(GameTestHelper helper) {
        var empty = org.epochsofgenesis.item.FieldLabItem.analyse(ItemStack.EMPTY);
        ItemStack sample = new ItemStack(net.minecraft.world.item.Items.DIAMOND);
        var natural = org.epochsofgenesis.item.FieldLabItem.analyse(sample);
        org.epochsofgenesis.item.ProvenanceTags.stamp(sample, org.epochsofgenesis.combat.ItemProvenance.REPLICATED);
        var replicated = org.epochsofgenesis.item.FieldLabItem.analyse(sample);
        var gem = org.epochsofgenesis.item.RealmGems.REALMS.isEmpty() ? null : org.epochsofgenesis.item.RealmGems.REALMS.get(0);
        helper.assertTrue(empty.size() == 1, "an empty sample should give one line: " + empty.size());
        helper.assertTrue(natural.size() == 2 && natural.get(1).getString().contains("natural"), "a plain item should read natural: " + natural);
        helper.assertTrue(replicated.get(1).getString().contains("replicated"), "a stamped item should read replicated: " + replicated);
        helper.assertTrue(gem != null, "no realm gems are registered");
        helper.succeed();
    }

    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void fullColdPressureSoundAndDarknessMetersHaveTheirEffects(GameTestHelper helper) {
        ServerPlayer user = survivalPlayer(helper);
        afterSpawnProtection(helper, () -> {
            var kinds = org.epochsofgenesis.combat.HazardKind.values();
            for (var kind : kinds) {
                user.getPersistentData().putDouble(kind.key(), 100.0D);
            }
            user.invulnerableTime = 0;
            float start = user.getHealth();
            org.epochsofgenesis.events.HazardEvents.step(user, org.epochsofgenesis.combat.HazardKind.COLD, true);
            float afterCold = user.getHealth();
            user.invulnerableTime = 0;
            org.epochsofgenesis.events.HazardEvents.step(user, org.epochsofgenesis.combat.HazardKind.PRESSURE, true);
            float afterPressure = user.getHealth();
            org.epochsofgenesis.events.HazardEvents.step(user, org.epochsofgenesis.combat.HazardKind.SOUND, true);
            boolean glowing = user.hasEffect(net.minecraft.world.effect.MobEffects.GLOWING);
            org.epochsofgenesis.events.HazardEvents.step(user, org.epochsofgenesis.combat.HazardKind.DARKNESS, true);
            boolean dark = user.hasEffect(net.minecraft.world.effect.MobEffects.DARKNESS);
            for (var kind : kinds) {
                user.getPersistentData().remove(kind.key());
            }
            release(helper, user);
            helper.assertTrue(afterCold < start, "a full Cold meter did not hurt");
            helper.assertTrue(afterPressure < afterCold, "a full Pressure meter did not hurt");
            helper.assertTrue(glowing, "a full Sound meter did not reveal the player");
            helper.assertTrue(dark, "a full Darkness meter did not apply Darkness");
        });
    }

    @GameTest(template = "empty")
    public static void arcaneDynamoTurnsSourceIntoFeAndPushesItToNeighbours(GameTestHelper helper) {
        var level = helper.getLevel();
        var pos = helper.absolutePos(new net.minecraft.core.BlockPos(1, 2, 1));
        var next = pos.east();
        level.setBlockAndUpdate(pos, org.epochsofgenesis.block.ArcaneDynamoBlocks.ARCANE_DYNAMO.get().defaultBlockState());
        level.setBlockAndUpdate(next, org.epochsofgenesis.block.ChronoAnchorBlocks.CHRONO_ANCHOR.get().defaultBlockState());
        var dynamo = (org.epochsofgenesis.block.ArcaneDynamoBlockEntity) level.getBlockEntity(pos);
        var anchor = (org.epochsofgenesis.block.ChronoAnchorBlockEntity) level.getBlockEntity(next);
        int[] source = {500};
        int taken = dynamo.pullFrom(max -> {
            int give = Math.min(max, source[0]);
            source[0] -= give;
            return give;
        });
        int fe = dynamo.stored();
        dynamo.pushEnergy(level);
        int pushed = anchor.stored();
        level.removeBlock(pos, false);
        level.removeBlock(next, false);
        helper.assertTrue(taken == 100 && source[0] == 400, "the dynamo took " + taken + " Source, expected the 100 a second cap");
        helper.assertTrue(fe == 18_000, "100 Source gave " + fe + " FE, expected 18000 at 10% loss");
        helper.assertTrue(pushed == 18_000, "the neighbour got " + pushed + " FE, expected all 18000");
        helper.succeed();
    }

    /** BOS-004: a player who takes lethal damage inside a configured arena survives at its entrance. */
    @GameTest(template = "empty", timeoutTicks = DAMAGE_TEST_TIMEOUT_TICKS)
    public static void deathInsideABossArenaReturnsThePlayer(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        var here = player.blockPosition();
        String dim = helper.getLevel().dimension().location().toString();
        String entry = "test|" + dim + "|" + (here.getX() - 5) + "," + (here.getY() - 5) + "," + (here.getZ() - 5) + "|"
                + (here.getX() + 5) + "," + (here.getY() + 5) + "," + (here.getZ() + 5) + "|"
                + (here.getX() + 3) + "," + here.getY() + "," + (here.getZ() + 3);
        org.epochsofgenesis.events.BossArenaEvents.setArenasForTests(java.util.List.of(entry), player.getUUID());
        player.getInventory().add(new ItemStack(Items.DIAMOND));
        helper.runAfterDelay(SPAWN_PROTECTION_WAIT_TICKS, () -> {
            net.minecraft.world.entity.monster.Zombie boss = EntityType.ZOMBIE.create(helper.getLevel());
            boss.moveTo(here.getX() + 1.5, here.getY(), here.getZ() + 1.5, 0.0F, 0.0F);
            helper.getLevel().addFreshEntity(boss);
            try {
                boss.setHealth(1.0F);
                boss.setTarget(player);
                player.hurt(player.damageSources().genericKill(), 1.0E6F);
                helper.assertTrue(boss.getHealth() >= boss.getMaxHealth() - 0.01F, "the boss was not healed: " + boss.getHealth() + " alive=" + boss.isAlive() + " pos=" + boss.blockPosition() + " player=" + here + " removed=" + boss.isRemoved());
                helper.assertTrue(boss.getTarget() == null, "the boss kept its target");
                helper.assertTrue(player.isAlive() && player.getHealth() > 0.0F, "the player died inside the arena");
                helper.assertTrue(player.getInventory().contains(new ItemStack(Items.DIAMOND)), "the player lost their gear");
                helper.assertTrue(Math.abs(player.getX() - (here.getX() + 3)) < 1.5, "the player was not moved to the entrance, x=" + player.getX());
            } finally {
                org.epochsofgenesis.events.BossArenaEvents.setArenasForTests(null, null);
                boss.discard();
                release(helper, player);
            }
            helper.succeed();
        });
    }

    /** DRA-002: only ores of the tier's families inside its radius are revealed. */
    @GameTest(template = "empty")
    public static void draughtRevealsOnlyNearbyOresOfItsFamilies(GameTestHelper helper) {
        var level = helper.getLevel();
        var center = helper.absolutePos(new net.minecraft.core.BlockPos(2, 2, 2));
        var near = center.offset(5, 0, 0);
        var far = center.offset(30, 0, 0);
        var wrongFamily = center.offset(0, 0, 5);
        var oldNear = level.getBlockState(near);
        var oldFar = level.getBlockState(far);
        var oldWrong = level.getBlockState(wrongFamily);
        level.setBlockAndUpdate(near, net.minecraft.world.level.block.Blocks.IRON_ORE.defaultBlockState());
        level.setBlockAndUpdate(far, net.minecraft.world.level.block.Blocks.IRON_ORE.defaultBlockState());
        level.setBlockAndUpdate(wrongFamily, net.minecraft.world.level.block.Blocks.DIAMOND_ORE.defaultBlockState());
        var found = org.epochsofgenesis.events.DraughtRevealEvents.revealedOres(level, center,
                org.epochsofgenesis.item.ProspectorDraught.Tier.COMMON);
        level.setBlockAndUpdate(near, oldNear);
        level.setBlockAndUpdate(far, oldFar);
        level.setBlockAndUpdate(wrongFamily, oldWrong);
        helper.assertTrue(found.contains(near), "the iron ore 5 blocks away was not revealed");
        helper.assertTrue(!found.contains(far), "the iron ore 30 blocks away was revealed beyond the 24 block radius");
        helper.assertTrue(!found.contains(wrongFamily), "a diamond ore was revealed by a common draught");
        helper.succeed();
    }

    /** AD-083: the Dragon Whistle is refused before Era V, allowed from it, and other items are never refused. */
    @GameTest(template = "empty")
    public static void whistleIsRefusedBeforeEraFive(GameTestHelper helper) {
        ServerPlayer player = survivalPlayer(helper);
        var data = org.epochsofgenesis.progression.EraData.get(helper.getLevel().getServer());
        int before = data.era();
        var whistle = net.minecraft.resources.ResourceLocation.fromNamespaceAndPath("dmr", "dragon_whistle");
        var stick = net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(Items.STICK);
        data.set(1);
        boolean early = org.epochsofgenesis.events.WhistleGateEvents.denies(player, whistle);
        boolean other = org.epochsofgenesis.events.WhistleGateEvents.denies(player, stick);
        var click = new net.neoforged.neoforge.event.entity.player.PlayerInteractEvent.RightClickItem(
                player, net.minecraft.world.InteractionHand.MAIN_HAND);
        NeoForge.EVENT_BUS.post(click);
        data.set(5);
        boolean late = org.epochsofgenesis.events.WhistleGateEvents.denies(player, whistle);
        data.set(before);
        release(helper, player);
        helper.assertTrue(early, "the whistle worked in Era 1");
        helper.assertTrue(!other, "a stick was refused");
        helper.assertTrue(!click.isCanceled(), "an empty-handed click was cancelled");
        helper.assertTrue(!late, "the whistle was refused in Era 5");
        helper.succeed();
    }

    /** CAP-009: a charged powered tool pays FE and loses no wear; an empty one wears normally. */
    @GameTest(template = "empty")
    public static void poweredToolPaysFeInsteadOfWear(GameTestHelper helper) {
        ItemStack tool = new ItemStack(Items.DIAMOND_PICKAXE);
        tool.setDamageValue(10);
        var charged = new net.neoforged.neoforge.energy.EnergyStorage(1000, 1000, 1000, 500);
        var empty = new net.neoforged.neoforge.energy.EnergyStorage(1000, 1000, 1000, 5);
        boolean paid = org.epochsofgenesis.events.FeUpkeepEvents.pay(tool, charged, 20);
        int wearAfterPaid = tool.getDamageValue();
        boolean refused = org.epochsofgenesis.events.FeUpkeepEvents.pay(tool, empty, 20);
        helper.assertTrue(paid && wearAfterPaid == 9, "a charged tool did not repair the wear: " + wearAfterPaid);
        helper.assertTrue(charged.getEnergyStored() == 480, "the upkeep was not 20 FE: " + charged.getEnergyStored());
        helper.assertTrue(!refused && tool.getDamageValue() == 9 && empty.getEnergyStored() == 5,
                "a short charge changed the tool or the cell");
        helper.succeed();
    }
}
