package org.epochsofgenesis.item;

import java.util.List;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.ClickEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.HoverEvent;
import net.minecraft.network.chat.Style;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.block.state.BlockState;
import org.epochsofgenesis.progression.EraData;

/**
 * Codex Lens (ITM-001, Era II, AD-065): used on a block it names the block, its source mod and its tags. The id is
 * click-to-copy so it can be pasted into the Codex or EMI search box; opening those screens is client-only and is
 * not done from here.
 */
public final class CodexLensItem extends Item {
    public CodexLensItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResult useOn(UseOnContext context) {
        if (!(context.getPlayer() instanceof ServerPlayer user)) {
            return InteractionResult.sidedSuccess(context.getLevel().isClientSide);
        }
        if (EraData.get(user.server).era() < CodexLensLines.ERA) {
            user.displayClientMessage(Component.translatable("cdg.codex_lens.too_early", CodexLensLines.ERA), true);
            return InteractionResult.FAIL;
        }
        BlockState state = context.getLevel().getBlockState(context.getClickedPos());
        ResourceLocation id = BuiltInRegistries.BLOCK.getKey(state.getBlock());
        user.sendSystemMessage(Component.translatable("cdg.codex_lens.block", state.getBlock().getName(), id.toString())
                .withStyle(Style.EMPTY
                        .withClickEvent(new ClickEvent(ClickEvent.Action.COPY_TO_CLIPBOARD, id.toString()))
                        .withHoverEvent(new HoverEvent(HoverEvent.Action.SHOW_TEXT, Component.translatable("cdg.codex_lens.copy")))));
        user.sendSystemMessage(Component.translatable("cdg.codex_lens.mod", id.getNamespace()));
        List<String> all = state.getTags().map(t -> t.location().toString()).toList();
        if (!all.isEmpty()) {
            user.sendSystemMessage(Component.translatable("cdg.codex_lens.tags", String.join(", ", CodexLensLines.pickTags(all))));
            int hidden = CodexLensLines.hidden(all.size());
            if (hidden > 0) {
                user.sendSystemMessage(Component.translatable("cdg.codex_lens.more", hidden));
            }
        }
        return InteractionResult.SUCCESS;
    }
}
