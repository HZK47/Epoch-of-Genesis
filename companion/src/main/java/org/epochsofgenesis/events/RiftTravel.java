package org.epochsofgenesis.events;

import com.mojang.brigadier.CommandDispatcher;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import org.epochsofgenesis.block.RiftAnchorData;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.progression.EraData;
import org.epochsofgenesis.travel.RiftAnchorRules;
import org.epochsofgenesis.travel.TravelTiers;

/** {@code /cdg rift}: returns the player to their Rift Anchor from any dimension (TRV-005, TRV-001 Era VI). */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class RiftTravel {
    public static final String READY_KEY = "cdg_rift_ready_at";

    public enum Outcome { JUMPED, ERA_LOCKED, IN_COMBAT, NO_ANCHOR, ON_COOLDOWN, NOT_ENOUGH_FE }

    private RiftTravel() {}

    @SubscribeEvent
    public static void register(RegisterCommandsEvent event) {
        CommandDispatcher<CommandSourceStack> d = event.getDispatcher();
        d.register(Commands.literal("cdg").then(Commands.literal("rift").executes(ctx -> {
            ServerPlayer player = ctx.getSource().getPlayerOrException();
            Outcome outcome = jump(player);
            if (outcome != Outcome.JUMPED) {
                ctx.getSource().sendFailure(Component.translatable("cdg.rift." + outcome.name().toLowerCase()));
                return 0;
            }
            return 1;
        })));
    }

    public static Outcome jump(ServerPlayer player) {
        var server = player.server;
        if (!TravelTiers.available(TravelTiers.Tier.RIFT_ANCHOR, EraData.get(server).era())) {
            return Outcome.ERA_LOCKED;
        }
        if (CdgGameplayEvents.isInCombatLock(player)) {
            return Outcome.IN_COMBAT;
        }
        var anchor = RiftAnchorData.get(server).of(player.getUUID());
        ServerLevel target = anchor.map(a -> server.getLevel(a.dimension())).orElse(null);
        if (target == null) {
            return Outcome.NO_ANCHOR;
        }
        RiftAnchorRules.Config config = org.epochsofgenesis.config.CdgServerConfig.get().riftConfig();
        long now = player.level().getGameTime();
        if (now < player.getPersistentData().getLong(READY_KEY)) {
            return Outcome.ON_COOLDOWN;
        }
        var cells = CdgGameplayEvents.wornCells(player);
        if (EnergyDraw.available(cells) < config.feePerJump()) {
            return Outcome.NOT_ENOUGH_FE;
        }
        EnergyDraw.draw(cells, config.feePerJump());
        player.getPersistentData().putLong(READY_KEY, now + config.cooldownTicks());
        var pos = anchor.get().pos();
        org.epochsofgenesis.travel.RealmDiscoveryData.markTeleport(player, player.level().getGameTime(), 5L);
        player.teleportTo(target, pos.getX() + 0.5D, pos.getY() + 1.0D, pos.getZ() + 0.5D, player.getYRot(), player.getXRot());
        return Outcome.JUMPED;
    }
}
