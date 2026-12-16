package org.epochsofgenesis.gear;

import com.mojang.serialization.Codec;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.codec.ByteBufCodecs;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.registries.DeferredHolder;
import net.neoforged.neoforge.registries.DeferredRegister;

/** The permanent grade carried by crafted gear (GRD-001): grade name and maker name, as item data. */
public final class GradeComponents {
    private static final DeferredRegister<DataComponentType<?>> TYPES =
            DeferredRegister.create(Registries.DATA_COMPONENT_TYPE, "cdg");

    public record Graded(String grade, String maker) {
        public static final Codec<Graded> CODEC = Codec.STRING.listOf(2, 2).xmap(
                list -> new Graded(list.get(0), list.get(1)), g -> java.util.List.of(g.grade(), g.maker()));
    }

    public static final DeferredHolder<DataComponentType<?>, DataComponentType<Graded>> GRADE =
            TYPES.register("grade", () -> DataComponentType.<Graded>builder()
                    .persistent(Graded.CODEC)
                    .networkSynchronized(ByteBufCodecs.fromCodec(Graded.CODEC))
                    .build());

    private GradeComponents() {}

    public static void register(IEventBus modBus) {
        TYPES.register(modBus);
    }
}
