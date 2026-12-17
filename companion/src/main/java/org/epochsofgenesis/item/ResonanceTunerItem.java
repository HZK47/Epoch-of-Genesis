package org.epochsofgenesis.item;

import net.minecraft.core.component.DataComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.component.CustomData;
import net.minecraft.world.level.Level;
import org.epochsofgenesis.progression.EraData;

/** Resonance Tuner (ITM-001, Era V): held in one hand, it tunes the realm gem in the other to the realm the player stands in. */
public final class ResonanceTunerItem extends Item {
    public ResonanceTunerItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        ItemStack tuner = player.getItemInHand(hand);
        if (!(level instanceof ServerLevel server)) {
            return InteractionResultHolder.sidedSuccess(tuner, level.isClientSide);
        }
        if (EraData.get(server.getServer()).era() < ResonanceTuning.ERA) {
            player.displayClientMessage(Component.translatable("cdg.tuner.too_early", ResonanceTuning.ERA), true);
            return InteractionResultHolder.fail(tuner);
        }
        ItemStack gem = player.getItemInHand(hand == InteractionHand.MAIN_HAND ? InteractionHand.OFF_HAND : InteractionHand.MAIN_HAND);
        if (!(gem.getItem() instanceof RealmGemItem)) {
            player.displayClientMessage(Component.translatable("cdg.tuner.no_gem"), true);
            return InteractionResultHolder.fail(tuner);
        }
        var realm = ResonanceTuning.realmOf(level.dimension().location().toString());
        if (realm.isEmpty()) {
            player.displayClientMessage(Component.translatable("cdg.tuner.not_a_realm"), true);
            return InteractionResultHolder.fail(tuner);
        }
        CustomData.update(DataComponents.CUSTOM_DATA, gem, tag -> tag.putString(ResonanceTuning.TUNED_KEY, realm.get()));
        player.displayClientMessage(Component.translatable("cdg.tuner.tuned", realm.get()), true);
        return InteractionResultHolder.consume(tuner);
    }
}
