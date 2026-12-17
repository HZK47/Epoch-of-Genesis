package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.epochsofgenesis.combat.GrappleMath;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.events.CdgGameplayEvents;

/**
 * Grapple Coil (GAD-006): pulls you to the block you look at, or reels a light mob (up to 10 hearts) to you,
 * within 24 blocks, for 10k FE and 15 Heat. The "line can be cut by damage" counter is not built.
 */
public final class GrappleCoilItem extends Item implements BeltGadget {
    public static final double RANGE_BLOCKS = 24.0D;

    public GrappleCoilItem(Properties properties) {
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
        var entityHit = net.minecraft.world.entity.projectile.ProjectileUtil.getEntityHitResult(user.level(), user, from, to,
                user.getBoundingBox().expandTowards(user.getLookAngle().scale(RANGE_BLOCKS)).inflate(1.0D),
                e -> e instanceof Mob && e.isPickable());
        HitResult blockHit = user.level().clip(new ClipContext(from, to, ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, user));
        Mob mob = null;
        Vec3 anchor = null;
        if (entityHit != null && (blockHit.getType() == HitResult.Type.MISS
                || from.distanceToSqr(entityHit.getLocation()) <= from.distanceToSqr(blockHit.getLocation()))) {
            mob = (Mob) entityHit.getEntity();
            if (!GrappleMath.isLightMob(mob.getMaxHealth())) {
                user.displayClientMessage(Component.translatable("cdg.grapple.too_heavy"), true);
                return false;
            }
        } else if (blockHit.getType() != HitResult.Type.MISS) {
            anchor = blockHit.getLocation();
        } else {
            user.displayClientMessage(Component.translatable("cdg.grapple.no_anchor"), true);
            return false;
        }
        if (!CdgGameplayEvents.fireUtility(user, UtilityGadget.GRAPPLE_COIL)) {
            user.displayClientMessage(Component.translatable("cdg.grapple.no_power"), true);
            return false;
        }
        if (mob != null) {
            pull(mob, user.position());
        } else {
            pull(user, anchor);
            user.fallDistance = 0.0F;
        }
        return true;
    }

    /** Sets the entity moving toward {@code anchor} using the pure pull rule. */
    public static void pull(LivingEntity entity, Vec3 anchor) {
        Vec3 offset = anchor.subtract(entity.position());
        double[] v = GrappleMath.pull(offset.x, offset.y + 0.3D, offset.z);
        entity.setDeltaMovement(v[0], v[1], v[2]);
        entity.hurtMarked = true;
    }
}
