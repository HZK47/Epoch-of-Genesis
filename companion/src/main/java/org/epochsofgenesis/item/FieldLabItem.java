package org.epochsofgenesis.item;

import java.util.ArrayList;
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
import org.epochsofgenesis.combat.ItemProvenance;
import org.epochsofgenesis.progression.EraData;

/**
 * Field Lab (ITM-001, Era IV, AD-064): portable analysis kit. Used with a sample in the other hand it reports the
 * sample's provenance (natural, replicated, synthetic or unreadable) and, for a realm gem, its realm and element.
 */
public final class FieldLabItem extends Item {
    public static final int ERA = 4;

    public FieldLabItem(Properties properties) {
        super(properties);
    }

    /** The report lines for one sample; empty stack gives a single "nothing to analyse" line. */
    public static List<Component> analyse(ItemStack sample) {
        List<Component> lines = new ArrayList<>();
        if (sample.isEmpty()) {
            lines.add(Component.translatable("cdg.field_lab.empty"));
            return lines;
        }
        lines.add(Component.translatable("cdg.field_lab.sample", sample.getHoverName()));
        lines.add(ProvenanceTags.of(sample)
                .map(p -> Component.translatable("cdg.field_lab.provenance." + p.tagValue()))
                .orElseGet(() -> Component.translatable("cdg.provenance.invalid")));
        if (sample.getItem() instanceof RealmGemItem gem) {
            lines.add(Component.translatable("cdg.field_lab.gem", gem.realm(), gem.element().name().toLowerCase(java.util.Locale.ROOT)));
        }
        return lines;
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        ItemStack stack = player.getItemInHand(hand);
        if (!(level instanceof ServerLevel server) || !(player instanceof ServerPlayer user)) {
            return InteractionResultHolder.sidedSuccess(stack, level.isClientSide);
        }
        if (EraData.get(server.getServer()).era() < ERA) {
            user.displayClientMessage(Component.translatable("cdg.field_lab.too_early", ERA), true);
            return InteractionResultHolder.fail(stack);
        }
        ItemStack sample = player.getItemInHand(hand == InteractionHand.MAIN_HAND ? InteractionHand.OFF_HAND : InteractionHand.MAIN_HAND);
        analyse(sample).forEach(user::sendSystemMessage);
        return InteractionResultHolder.success(stack);
    }
}
