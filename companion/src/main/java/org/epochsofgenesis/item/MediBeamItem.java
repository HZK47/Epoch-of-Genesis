package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.UseAnim;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.events.CdgGameplayEvents;

/**
 * Medi-Beam (GAD-006): hold use on an allied player in line of sight to heal them 1 heart per second for 5k FE and
 * 4 Heat per second. A belt hotkey fires one second of beam. Allied means the same scoreboard team.
 */
public final class MediBeamItem extends Item implements BeltGadget {
    public static final double RANGE_BLOCKS = 12.0D;
    public static final float HEAL_PER_SECOND = 2.0F;

    public MediBeamItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        player.startUsingItem(hand);
        return InteractionResultHolder.consume(player.getItemInHand(hand));
    }

    @Override
    public int getUseDuration(ItemStack stack, LivingEntity entity) {
        return 72_000;
    }

    @Override
    public UseAnim getUseAnimation(ItemStack stack) {
        return UseAnim.BOW;
    }

    @Override
    public void onUseTick(Level level, LivingEntity user, ItemStack stack, int remaining) {
        if (!level.isClientSide && user instanceof ServerPlayer player && (getUseDuration(stack, user) - remaining) % 20 == 0) {
            if (!pulse(player)) {
                player.stopUsingItem();
            }
        }
    }

    @Override
    public boolean activate(ServerPlayer user) {
        return pulse(user);
    }

    /** One second of beam at the allied player in sight; false (and a message) if none or no power. */
    public boolean pulse(ServerPlayer user) {
        Player target = findAlly(user);
        if (target == null) {
            user.displayClientMessage(Component.translatable("cdg.medibeam.no_target"), true);
            return false;
        }
        if (!CdgGameplayEvents.fireUtility(user, UtilityGadget.MEDI_BEAM)) {
            user.displayClientMessage(Component.translatable("cdg.medibeam.no_power"), true);
            return false;
        }
        heal(target);
        return true;
    }

    public static void heal(LivingEntity target) {
        target.heal(HEAL_PER_SECOND);
    }

    /** The allied player under the crosshair within range and with no block between. */
    static Player findAlly(ServerPlayer user) {
        Vec3 from = user.getEyePosition();
        Vec3 to = from.add(user.getLookAngle().scale(RANGE_BLOCKS));
        var hit = net.minecraft.world.entity.projectile.ProjectileUtil.getEntityHitResult(user.level(), user, from, to,
                user.getBoundingBox().expandTowards(user.getLookAngle().scale(RANGE_BLOCKS)).inflate(1.0D),
                e -> e instanceof Player other && other != user && other.isAlliedTo(user));
        if (hit == null) {
            return null;
        }
        HitResult wall = user.level().clip(new ClipContext(from, hit.getLocation(), ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, user));
        return wall.getType() == HitResult.Type.MISS ? (Player) hit.getEntity() : null;
    }
}
