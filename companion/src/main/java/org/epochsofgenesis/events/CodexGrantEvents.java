package org.epochsofgenesis.events;

import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.ModList;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.level.BlockEvent;
import org.epochsofgenesis.bootstrap.CdgCore;

/**
 * QST-002 (AD-079): a player gets the Codex (a Patchouli guide book, book id {@code cdg:codex}) once, when they place
 * a MineColonies Town Hall (structure doc I-1). The grant is recorded in the player's persistent data, so a player who
 * drops the book is not given another.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class CodexGrantEvents {
    public static final String GIVEN_KEY = "cdg_codex_given";
    public static final String TOWN_HALL = "minecolonies:blockhuttownhall";

    private CodexGrantEvents() {}

    @SubscribeEvent
    public static void onPlace(BlockEvent.EntityPlaceEvent event) {
        if (!(event.getEntity() instanceof ServerPlayer player) || !ModList.get().isLoaded("patchouli")
                || !TOWN_HALL.equals(BuiltInRegistries.BLOCK.getKey(event.getPlacedBlock().getBlock()).toString())) {
            return;
        }
        CompoundTag data = player.getPersistentData();
        if (data.getBoolean(GIVEN_KEY)) {
            return;
        }
        ItemStack book = codexBook();
        if (book.isEmpty()) {
            return;
        }
        data.putBoolean(GIVEN_KEY, true);
        if (!player.getInventory().add(book)) {
            player.drop(book, false);
        }
    }

    /** The Patchouli guide book set to the Codex, or an empty stack when Patchouli's item or component is missing. */
    @SuppressWarnings("unchecked")
    public static ItemStack codexBook() {
        Item item = BuiltInRegistries.ITEM.getOptional(ResourceLocation.parse("patchouli:guide_book")).orElse(null);
        DataComponentType<?> type = BuiltInRegistries.DATA_COMPONENT_TYPE
                .getOptional(ResourceLocation.parse("patchouli:book")).orElse(null);
        if (item == null || type == null) {
            return ItemStack.EMPTY;
        }
        ItemStack stack = new ItemStack(item);
        stack.set((DataComponentType<ResourceLocation>) type, ResourceLocation.fromNamespaceAndPath("cdg", "codex"));
        return stack;
    }
}
