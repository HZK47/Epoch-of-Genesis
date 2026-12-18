package org.epochsofgenesis.item;

import java.util.List;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.neoforged.fml.ModList;
import org.epochsofgenesis.progression.EraData;

/**
 * Colony Ledger (ITM-001, Era II, AD-062): lists the MineColonies colonies the user owns in this dimension with
 * their citizen counts. It does nothing without MineColonies installed.
 */
public final class ColonyLedgerItem extends Item {
    public ColonyLedgerItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        ItemStack stack = player.getItemInHand(hand);
        if (!(level instanceof ServerLevel server) || !(player instanceof ServerPlayer user)) {
            return InteractionResultHolder.sidedSuccess(stack, level.isClientSide);
        }
        if (EraData.get(server.getServer()).era() < ColonyLedgerLines.ERA) {
            user.displayClientMessage(Component.translatable("cdg.colony_ledger.too_early", ColonyLedgerLines.ERA), true);
            return InteractionResultHolder.fail(stack);
        }
        if (!ModList.get().isLoaded("minecolonies")) {
            user.displayClientMessage(Component.translatable("cdg.colony_ledger.no_colonies_mod"), true);
            return InteractionResultHolder.fail(stack);
        }
        List<String> lines = ColonyLedgerBridge.linesFor(server, user);
        if (lines.isEmpty()) {
            user.sendSystemMessage(Component.translatable("cdg.colony_ledger.none"));
        } else {
            user.sendSystemMessage(Component.translatable("cdg.colony_ledger.header", lines.size()));
            lines.forEach(line -> user.sendSystemMessage(Component.literal(line)));
        }
        return InteractionResultHolder.success(stack);
    }
}
