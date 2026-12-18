package org.epochsofgenesis.events;

import com.mojang.serialization.MapCodec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import it.unimi.dsi.fastutil.objects.ObjectArrayList;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.tags.TagKey;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.storage.loot.LootContext;
import net.minecraft.world.level.storage.loot.predicates.LootItemCondition;
import net.neoforged.neoforge.common.loot.IGlobalLootModifier;
import net.neoforged.neoforge.common.loot.LootModifier;

/** CAP-010 (AD-069): generated loot never contains an item of the {@code cdg:creative_only} tag. */
public final class LootCreativeStrip extends LootModifier {
    public static final TagKey<Item> CREATIVE_ONLY = TagKey.create(Registries.ITEM, ResourceLocation.fromNamespaceAndPath("cdg", "creative_only"));
    public static final MapCodec<LootCreativeStrip> CODEC = RecordCodecBuilder.mapCodec(
            inst -> codecStart(inst).apply(inst, LootCreativeStrip::new));

    public LootCreativeStrip(LootItemCondition[] conditions) {
        super(conditions);
    }

    @Override
    protected ObjectArrayList<ItemStack> doApply(ObjectArrayList<ItemStack> loot, LootContext context) {
        loot.removeIf(stack -> stack.is(CREATIVE_ONLY));
        return loot;
    }

    @Override
    public MapCodec<? extends IGlobalLootModifier> codec() {
        return CODEC;
    }
}
