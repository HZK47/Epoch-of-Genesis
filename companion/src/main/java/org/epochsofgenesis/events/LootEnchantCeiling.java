package org.epochsofgenesis.events;

import com.mojang.serialization.MapCodec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import it.unimi.dsi.fastutil.objects.ObjectArrayList;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.storage.loot.LootContext;
import net.minecraft.world.level.storage.loot.predicates.LootItemCondition;
import net.neoforged.neoforge.common.loot.IGlobalLootModifier;
import net.neoforged.neoforge.common.loot.LootModifier;
import org.epochsofgenesis.combat.AnvilTiers;
import org.epochsofgenesis.progression.EraData;

/** Clamps enchantments on generated loot to the world era's loot ceiling (ENC-002). */
public final class LootEnchantCeiling extends LootModifier {
    public static final MapCodec<LootEnchantCeiling> CODEC = RecordCodecBuilder.mapCodec(
            inst -> codecStart(inst).apply(inst, LootEnchantCeiling::new));

    public LootEnchantCeiling(LootItemCondition[] conditions) {
        super(conditions);
    }

    @Override
    protected ObjectArrayList<ItemStack> doApply(ObjectArrayList<ItemStack> loot, LootContext context) {
        var server = context.getLevel().getServer();
        if (server == null) {
            return loot;
        }
        int tier = AnvilTiers.lootTier(EraData.get(server).era());
        for (ItemStack stack : loot) {
            AnvilEvents.clampToTier(stack, tier);
        }
        return loot;
    }

    @Override
    public MapCodec<? extends IGlobalLootModifier> codec() {
        return CODEC;
    }
}
