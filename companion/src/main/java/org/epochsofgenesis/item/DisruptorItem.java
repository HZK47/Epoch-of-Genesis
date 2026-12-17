package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.effect.MobEffectCategory;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.events.CdgGameplayEvents;

/**
 * Disruptor (GAD-006): used on a target at short range, strips one beneficial effect for 30k FE and 30 Heat.
 * Shield stripping and the Stim Projector counter beyond removing the effect are not built.
 */
public final class DisruptorItem extends Item implements BeltGadget {
    public static final double RANGE_BLOCKS = 6.0D;

    public DisruptorItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResult interactLivingEntity(ItemStack stack, Player player, LivingEntity target, InteractionHand hand) {
        if (player.level().isClientSide || !(player instanceof ServerPlayer user)) {
            return InteractionResult.sidedSuccess(player.level().isClientSide);
        }
        if (!CdgGameplayEvents.fireUtility(user, UtilityGadget.DISRUPTOR)) {
            user.displayClientMessage(Component.translatable("cdg.disruptor.no_power"), true);
            return InteractionResult.FAIL;
        }
        strip(target);
        return InteractionResult.CONSUME;
    }

    @Override
    public boolean activate(ServerPlayer user) {
        var from = user.getEyePosition();
        var to = from.add(user.getLookAngle().scale(RANGE_BLOCKS));
        var hit = net.minecraft.world.entity.projectile.ProjectileUtil.getEntityHitResult(user.level(), user, from, to,
                user.getBoundingBox().expandTowards(user.getLookAngle().scale(RANGE_BLOCKS)).inflate(1.0D),
                e -> e instanceof LivingEntity && e.isPickable() && e != user);
        if (hit == null || !(hit.getEntity() instanceof LivingEntity target)) {
            user.displayClientMessage(Component.translatable("cdg.disruptor.no_target"), true);
            return false;
        }
        if (!CdgGameplayEvents.fireUtility(user, UtilityGadget.DISRUPTOR)) {
            user.displayClientMessage(Component.translatable("cdg.disruptor.no_power"), true);
            return false;
        }
        strip(target);
        return true;
    }

    /** Removes the first beneficial effect from the target; returns true if there was one. */
    public static boolean strip(LivingEntity target) {
        for (var effect : target.getActiveEffects()) {
            if (effect.getEffect().value().getCategory() == MobEffectCategory.BENEFICIAL) {
                target.removeEffect(effect.getEffect());
                return true;
            }
        }
        return false;
    }
}
