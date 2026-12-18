package org.epochsofgenesis.events;

import com.mojang.serialization.MapCodec;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.common.loot.IGlobalLootModifier;
import net.neoforged.neoforge.registries.DeferredRegister;
import net.neoforged.neoforge.registries.NeoForgeRegistries;

/** Registers the pack's global loot modifier serializers. */
public final class LootModifiers {
    private static final DeferredRegister<MapCodec<? extends IGlobalLootModifier>> SERIALIZERS =
            DeferredRegister.create(NeoForgeRegistries.Keys.GLOBAL_LOOT_MODIFIER_SERIALIZERS, "cdg");

    static {
        SERIALIZERS.register("enchant_ceiling", () -> LootEnchantCeiling.CODEC);
        SERIALIZERS.register("creative_strip", () -> LootCreativeStrip.CODEC);
    }

    private LootModifiers() {}

    public static void register(IEventBus modBus) {
        SERIALIZERS.register(modBus);
    }
}
