package org.epochsofgenesis.item;

import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.UseAnim;
import net.minecraft.world.level.Level;
import org.epochsofgenesis.combat.HazardKind;

/**
 * Return Kit (AD-059): when used it clears the Temporal drift meter and sends the player to their
 * respawn point (or the world spawn when none is set), the way out of a Chrono Dawn visit.
 */
public final class ReturnKitItem extends Item {
    private static final int USE_TICKS = 60;

    public ReturnKitItem(Properties properties) {
        super(properties);
    }

    @Override
    public UseAnim getUseAnimation(ItemStack stack) {
        return UseAnim.BOW;
    }

    @Override
    public int getUseDuration(ItemStack stack, LivingEntity entity) {
        return USE_TICKS;
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        player.startUsingItem(hand);
        return InteractionResultHolder.consume(player.getItemInHand(hand));
    }

    @Override
    public ItemStack finishUsingItem(ItemStack stack, Level level, LivingEntity entity) {
        if (level.isClientSide || !(entity instanceof ServerPlayer player) || !(level instanceof ServerLevel)) {
            return stack;
        }
        player.getPersistentData().remove(HazardKind.TEMPORAL.key());
        ServerLevel target = player.server.getLevel(player.getRespawnDimension());
        if (target == null) {
            target = player.server.overworld();
        }
        BlockPos spot = player.getRespawnDimension().equals(target.dimension()) && player.getRespawnPosition() != null
                ? player.getRespawnPosition() : target.getSharedSpawnPos();
        player.teleportTo(target, spot.getX() + 0.5D, spot.getY() + 1.0D, spot.getZ() + 0.5D, player.getYRot(), player.getXRot());
        player.displayClientMessage(Component.translatable("cdg.return_kit.used"), true);
        if (!player.getAbilities().instabuild) {
            stack.shrink(1);
        }
        return stack;
    }
}
