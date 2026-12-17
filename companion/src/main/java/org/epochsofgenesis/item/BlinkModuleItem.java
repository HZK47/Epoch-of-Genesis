package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.events.CdgGameplayEvents;

/**
 * Blink Module (GAD-006): teleports up to 8 blocks along the view, stopping short of a wall, for 20k FE and 30 Heat,
 * then a 3 s cooldown (an item cooldown here; the shared mobility cooldown, Grav Anchor fields and arena walls are not built).
 */
public final class BlinkModuleItem extends Item implements BeltGadget {
    public static final double RANGE_BLOCKS = 8.0D;
    public static final int COOLDOWN_TICKS = 3 * 20;
    /** Distance kept from a wall so the player does not end up inside it. */
    private static final double WALL_MARGIN = 0.6D;

    public BlinkModuleItem(Properties properties) {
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
        if (user.getCooldowns().isOnCooldown(this)) {
            return false;
        }
        if (!CdgGameplayEvents.fireUtility(user, UtilityGadget.BLINK_MODULE)) {
            user.displayClientMessage(Component.translatable("cdg.blink.no_power"), true);
            return false;
        }
        blink(user);
        user.getCooldowns().addCooldown(this, COOLDOWN_TICKS);
        return true;
    }

    /** Moves the player along their view, stopping before the first block; returns the distance moved. */
    public static double blink(ServerPlayer user) {
        Vec3 from = user.getEyePosition();
        Vec3 to = from.add(user.getLookAngle().scale(RANGE_BLOCKS));
        HitResult hit = user.level().clip(new ClipContext(from, to, ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, user));
        double travel = hit.getType() == HitResult.Type.MISS ? RANGE_BLOCKS
                : Math.max(0.0D, from.distanceTo(hit.getLocation()) - WALL_MARGIN);
        Vec3 target = user.position().add(user.getLookAngle().scale(travel));
        user.teleportTo(target.x, target.y, target.z);
        user.fallDistance = 0.0F;
        return travel;
    }
}
