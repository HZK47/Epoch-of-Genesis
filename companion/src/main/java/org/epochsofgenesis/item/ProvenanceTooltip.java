package org.epochsofgenesis.item;

import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.player.ItemTooltipEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.ItemProvenance;

/** Shows replicated and synthetic items as such in their tooltip (PVP-010: the tag is visible). */
@EventBusSubscriber(modid = CdgCore.MOD_ID, value = Dist.CLIENT)
public final class ProvenanceTooltip {
    private ProvenanceTooltip() {}

    @SubscribeEvent
    public static void onTooltip(ItemTooltipEvent event) {
        ProvenanceTags.of(event.getItemStack()).ifPresentOrElse(provenance -> {
            if (provenance != ItemProvenance.NATURAL) {
                event.getToolTip().add(Component.translatable("cdg.provenance." + provenance.tagValue())
                        .withStyle(ChatFormatting.DARK_AQUA));
            }
        }, () -> event.getToolTip().add(Component.translatable("cdg.provenance.invalid").withStyle(ChatFormatting.RED)));
    }
}
