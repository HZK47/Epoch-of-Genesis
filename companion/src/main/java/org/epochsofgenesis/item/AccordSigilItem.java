package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import org.epochsofgenesis.events.BossScalingEvents;

/**
 * Accord Sigil (BOS-001): used on a boss before the fight, or within 30 seconds of the first hit, it
 * switches that boss to Assisted mode. Consumed on success. Crafting, the summon-point choice and the
 * reward rules (half loot, no trophy or title) are not built yet.
 */
public final class AccordSigilItem extends Item {
    public AccordSigilItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResult interactLivingEntity(ItemStack stack, Player player, LivingEntity target, InteractionHand hand) {
        if (player.level() instanceof ServerLevel level && player instanceof ServerPlayer sp) {
            if (BossScalingEvents.tryAssist(level, target)) {
                if (!player.getAbilities().instabuild) {
                    stack.shrink(1);
                }
                sp.displayClientMessage(Component.translatable("cdg.sigil.assisted"), true);
            } else {
                sp.displayClientMessage(Component.translatable("cdg.sigil.refused"), true);
            }
            return InteractionResult.SUCCESS;
        }
        return InteractionResult.sidedSuccess(player.level().isClientSide);
    }
}
