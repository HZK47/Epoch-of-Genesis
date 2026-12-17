package org.epochsofgenesis.item;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.events.CdgGameplayEvents;

/**
 * Survey Scanner (GAD-006): reports the biome and any structures at your position for 5k FE and 5 Heat.
 * Survey objectives and a radius scan for structures are not built.
 */
public final class SurveyScannerItem extends Item implements BeltGadget {
    public SurveyScannerItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        ItemStack stack = player.getItemInHand(hand);
        if (level.isClientSide || !(player instanceof ServerPlayer user)) {
            return InteractionResultHolder.sidedSuccess(stack, level.isClientSide);
        }
        return activate(user) ? InteractionResultHolder.consume(stack) : InteractionResultHolder.fail(stack);
    }

    @Override
    public boolean activate(ServerPlayer user) {
        if (!CdgGameplayEvents.fireUtility(user, UtilityGadget.SURVEY_SCANNER)) {
            user.displayClientMessage(Component.translatable("cdg.survey.no_power"), true);
            return false;
        }
        for (Component line : report((ServerLevel) user.level(), user.blockPosition())) {
            user.sendSystemMessage(line);
        }
        return true;
    }

    /** The biome and structure ids at a position, as chat lines. */
    public static List<Component> report(ServerLevel level, BlockPos pos) {
        List<Component> lines = new ArrayList<>();
        String biome = level.getBiome(pos).unwrapKey().map(key -> key.location().toString()).orElse("unknown");
        lines.add(Component.translatable("cdg.survey.biome", biome, level.dimension().location().toString()));
        var structures = level.registryAccess().registryOrThrow(Registries.STRUCTURE);
        List<String> here = new ArrayList<>();
        for (var entry : level.structureManager().getAllStructuresAt(pos).keySet()) {
            var id = structures.getKey(entry);
            if (id != null) {
                here.add(id.toString());
            }
        }
        lines.add(here.isEmpty() ? Component.translatable("cdg.survey.no_structure")
                : Component.translatable("cdg.survey.structures", String.join(", ", here)));
        return lines;
    }
}
