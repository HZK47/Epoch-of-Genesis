package org.epochsofgenesis.network;

import io.netty.buffer.ByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import org.epochsofgenesis.bootstrap.CdgCore;

/** Client to server: fire the utility gadget in belt slot {@code slot} (0-3). */
public record BeltGadgetPayload(int slot) implements CustomPacketPayload {
    public static final Type<BeltGadgetPayload> TYPE =
            new Type<>(ResourceLocation.fromNamespaceAndPath(CdgCore.MOD_ID, "belt_gadget"));
    public static final StreamCodec<ByteBuf, BeltGadgetPayload> CODEC =
            ByteBufCodecs.VAR_INT.map(BeltGadgetPayload::new, BeltGadgetPayload::slot);

    @Override
    public Type<? extends CustomPacketPayload> type() {
        return TYPE;
    }
}
