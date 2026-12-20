package org.epochsofgenesis.events;

import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.phys.AABB;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.living.LivingDeathEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.BossArenas;
import org.epochsofgenesis.config.CdgServerConfig;

/**
 * BOS-004: a player who would die inside a configured boss arena is returned to its entrance at full health with
 * their gear, and every hostile mob inside is healed and loses its target, so the boss resets. Disabled while
 * {@code [bossArenas] arenas} is empty. A GameTest covers the player return and the heal-and-de-target of a zombie standing in for the boss; real bosses are not exercised.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class BossArenaEvents {
    private BossArenaEvents() {}

    /** Arena entries that replace the configured list while a GameTest runs. */
    private static volatile java.util.List<String> testArenas;

    /** Only this player is affected while test arenas are set (mock players of parallel GameTests share one spot). */
    private static volatile java.util.UUID testPlayer;

    public static void setArenasForTests(java.util.List<String> entries, java.util.UUID onlyPlayer) {
        testArenas = entries;
        testPlayer = onlyPlayer;
    }

    @SubscribeEvent
    public static void onDeath(LivingDeathEvent event) {
        if (!(event.getEntity() instanceof ServerPlayer player) || !(player.level() instanceof ServerLevel level)) {
            return;
        }
        if (testArenas != null && !player.getUUID().equals(testPlayer)) {
            return;
        }
        BossArenas arenas = BossArenas.parse(testArenas != null ? testArenas : CdgServerConfig.get().bossArenas());
        if (arenas.size() == 0) {
            return;
        }
        String dim = level.dimension().location().toString();
        BossArenas.Arena arena = arenas.at(dim, player.getX(), player.getY(), player.getZ()).orElse(null);
        if (arena == null) {
            return;
        }
        event.setCanceled(true);
        AABB box = new AABB(arena.minX(), arena.minY(), arena.minZ(), arena.maxX() + 1, arena.maxY() + 1,
                arena.maxZ() + 1);
        for (Mob mob : level.getEntitiesOfClass(Mob.class, box, m -> m instanceof Enemy)) {
            mob.setHealth(mob.getMaxHealth());
            mob.setTarget(null);
        }
        player.setHealth(player.getMaxHealth());
        player.removeAllEffects();
        player.clearFire();
        player.teleportTo(level, arena.entranceX(), arena.entranceY(), arena.entranceZ(), player.getYRot(),
                player.getXRot());
    }
}
