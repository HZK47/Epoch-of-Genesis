package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.events.CdgGameplayEvents;

/**
 * Gravity Snare (GAD-006): pulls a flying target (airborne, gliding, levitating) to the ground for 35k FE and
 * 40 Heat. The doc's "slow projectile that can be dodged" is simplified to an instant hit on the looked-at target.
 */
public final class GravitySnareItem extends Item implements BeltGadget {
    public static final double RANGE_BLOCKS = 24.0D;
    public static final double DOWN_SPEED = -1.6D;

    public GravitySnareItem(Properties properties) {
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
        Vec3 from = user.getEyePosition();
        Vec3 to = from.add(user.getLookAngle().scale(RANGE_BLOCKS));
        var hit = net.minecraft.world.entity.projectile.ProjectileUtil.getEntityHitResult(user.level(), user, from, to,
                user.getBoundingBox().expandTowards(user.getLookAngle().scale(RANGE_BLOCKS)).inflate(1.0D),
                e -> e instanceof LivingEntity && e.isPickable() && e != user);
        if (hit == null || !(hit.getEntity() instanceof LivingEntity target) || !isAirborne(target)) {
            user.displayClientMessage(Component.translatable("cdg.snare.no_target"), true);
            return false;
        }
        if (!CdgGameplayEvents.fireUtility(user, UtilityGadget.GRAVITY_SNARE)) {
            user.displayClientMessage(Component.translatable("cdg.snare.no_power"), true);
            return false;
        }
        snare(target);
        return true;
    }

    /** True for a target that is off the ground and not swimming or climbing. */
    public static boolean isAirborne(LivingEntity target) {
        return !target.onGround() && !target.isInWater() && !target.onClimbable();
    }

    /** Cancels levitation and slow falling, ends gliding, and slams the target downward. */
    public static void snare(LivingEntity target) {
        target.removeEffect(MobEffects.LEVITATION);
        target.removeEffect(MobEffects.SLOW_FALLING);
        if (target instanceof Player glider && glider.isFallFlying()) {
            glider.stopFallFlying();
        }
        target.setDeltaMovement(0.0D, DOWN_SPEED, 0.0D);
        target.hurtMarked = true;
    }
}
