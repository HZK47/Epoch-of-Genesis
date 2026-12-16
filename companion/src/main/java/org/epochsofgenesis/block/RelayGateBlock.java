package org.epochsofgenesis.block;

import com.mojang.serialization.MapCodec;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import org.epochsofgenesis.progression.EraData;
import org.epochsofgenesis.travel.RelayGateRules;
import org.epochsofgenesis.travel.RelayNetwork;
import org.epochsofgenesis.travel.TravelTiers;

/**
 * Relay Gate (TRV-001, TRV-004): using it sends the player to the selected gate (sneak-use cycles the selection; by default the next registered gate), drawing FE from this
 * gate's buffer and starting a per-player cooldown. Opens in Era III. A combat-locked player cannot use it. Prices come from the server config section {@code relay_gate}.
 */
public final class RelayGateBlock extends BaseEntityBlock {
    public static final MapCodec<RelayGateBlock> CODEC = simpleCodec(RelayGateBlock::new);
    public static final String READY_KEY = "cdg_relay_ready_at";

    public RelayGateBlock(Properties properties) {
        super(properties);
    }

    @Override
    protected MapCodec<? extends BaseEntityBlock> codec() {
        return CODEC;
    }

    @Override
    public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
        return new RelayGateBlockEntity(pos, state);
    }

    @Override
    protected RenderShape getRenderShape(BlockState state) {
        return RenderShape.MODEL;
    }

    @Override
    protected void onPlace(BlockState state, Level level, BlockPos pos, BlockState old, boolean moved) {
        if (level instanceof ServerLevel server) {
            RelayGateData.get(server.getServer()).add(new RelayGateData.Gate(level.dimension(), pos.immutable()));
        }
    }

    @Override
    protected void onRemove(BlockState state, Level level, BlockPos pos, BlockState newState, boolean moved) {
        if (level instanceof ServerLevel server && !state.is(newState.getBlock())) {
            RelayGateData.get(server.getServer()).remove(new RelayGateData.Gate(level.dimension(), pos.immutable()));
        }
        super.onRemove(state, level, pos, newState, moved);
    }

    @Override
    protected InteractionResult useWithoutItem(BlockState state, Level level, BlockPos pos, Player player, BlockHitResult hit) {
        if (!(level instanceof ServerLevel server) || !(player instanceof ServerPlayer sp)) {
            return InteractionResult.SUCCESS;
        }
        if (org.epochsofgenesis.events.CdgGameplayEvents.isInCombatLock(sp)) {
            sp.displayClientMessage(Component.translatable("cdg.relay.combat"), true);
            return InteractionResult.CONSUME;
        }
        int era = EraData.get(server.getServer()).era();
        if (!TravelTiers.available(TravelTiers.Tier.RELAY_GATE, era)) {
            sp.displayClientMessage(Component.translatable("cdg.relay.era_locked"), true);
            return InteractionResult.CONSUME;
        }
        RelayGateData.Gate here = new RelayGateData.Gate(level.dimension(), pos.immutable());
        List<RelayGateData.Gate> gates = RelayGateData.get(server.getServer()).gates();
        if (!(level.getBlockEntity(pos) instanceof RelayGateBlockEntity selector)) {
            return InteractionResult.CONSUME;
        }
        if (sp.isShiftKeyDown()) {
            int cycled = RelayNetwork.cycle(gates, here, selector.selected());
            if (cycled < 0) {
                sp.displayClientMessage(Component.translatable("cdg.relay.no_destination"), true);
            } else {
                selector.select(cycled);
                var at = gates.get(cycled);
                sp.displayClientMessage(Component.translatable("cdg.relay.selected",
                        at.pos().getX(), at.pos().getY(), at.pos().getZ(), at.dimension().location().toString()), true);
            }
            return InteractionResult.CONSUME;
        }
        int next = RelayNetwork.choose(gates, here, selector.selected());
        if (next < 0) {
            sp.displayClientMessage(Component.translatable("cdg.relay.no_destination"), true);
            return InteractionResult.CONSUME;
        }
        RelayGateData.Gate target = gates.get(next);
        ServerLevel targetLevel = server.getServer().getLevel(target.dimension());
        if (targetLevel == null || !(level.getBlockEntity(pos) instanceof RelayGateBlockEntity gate)) {
            return InteractionResult.CONSUME;
        }
        boolean crossDimension = !target.dimension().equals(level.dimension());
        double dx = pos.getX() - target.pos().getX();
        double dz = pos.getZ() - target.pos().getZ();
        var cost = new RelayGateRules(org.epochsofgenesis.config.CdgServerConfig.get().relayConfig()).price(Math.sqrt(dx * dx + dz * dz), crossDimension);
        long now = level.getGameTime();
        long ready = sp.getPersistentData().getLong(READY_KEY);
        if (now < ready) {
            sp.displayClientMessage(Component.translatable("cdg.relay.cooling", (ready - now + 19L) / 20L), true);
            return InteractionResult.CONSUME;
        }
        if (gate.energy().getEnergyStored() < cost.feCost()) {
            sp.displayClientMessage(Component.translatable("cdg.relay.low_fe", cost.feCost()), true);
            return InteractionResult.CONSUME;
        }
        gate.energy().extractEnergy((int) Math.min(cost.feCost(), Integer.MAX_VALUE), false);
        sp.getPersistentData().putLong(READY_KEY, now + cost.cooldownSeconds() * 20L);
        sp.teleportTo(targetLevel, target.pos().getX() + 0.5D, target.pos().getY() + 1.0D, target.pos().getZ() + 0.5D,
                sp.getYRot(), sp.getXRot());
        return InteractionResult.CONSUME;
    }
}
