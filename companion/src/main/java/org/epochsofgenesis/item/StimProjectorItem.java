package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.events.CdgGameplayEvents;

/**
 * Stim Projector (GAD-006): the user and allied players (same scoreboard team) within 8 blocks gain Speed I and
 * Haste I for 10 s, for 30k FE and 25 Heat. Held and used for now. The Disruptor counter is not built.
 */
public final class StimProjectorItem extends Item implements BeltGadget {
    public static final double RADIUS_BLOCKS = 8.0D;
    public static final int DURATION_TICKS = 10 * 20;

    public StimProjectorItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        ItemStack stack = player.getItemInHand(hand);
        if (level.isClientSide || !(player instanceof ServerPlayer user)) {
            return InteractionResultHolder.sidedSuccess(stack, level.isClientSide);
        }
        return activate(user) ? InteractionResultHolder.consume(stack) : InteractionResultHolder.fail(stack);
    }

    @Override
    public boolean activate(ServerPlayer user) {
        if (!CdgGameplayEvents.fireUtility(user, UtilityGadget.STIM_PROJECTOR)) {
            user.displayClientMessage(Component.translatable("cdg.stim.no_power"), true);
            return false;
        }
        stim(user);
        return true;
    }

    /** Applies the buff to the user and to allied players in range; returns how many players got it. */
    public static int stim(ServerPlayer user) {
        int count = 0;
        for (Player other : user.level().getEntitiesOfClass(Player.class, user.getBoundingBox().inflate(RADIUS_BLOCKS))) {
            if (other == user || (other.distanceToSqr(user) <= RADIUS_BLOCKS * RADIUS_BLOCKS && other.isAlliedTo(user))) {
                other.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SPEED, DURATION_TICKS, 0));
                other.addEffect(new MobEffectInstance(MobEffects.DIG_SPEED, DURATION_TICKS, 0));
                count++;
            }
        }
        return count;
    }
}
