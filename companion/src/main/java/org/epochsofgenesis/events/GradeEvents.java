package org.epochsofgenesis.events;

import java.util.random.RandomGenerator;
import net.minecraft.core.component.DataComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.player.ItemTooltipEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.gear.GradeComponents;
import org.epochsofgenesis.gear.GradeComponents.Graded;
import org.epochsofgenesis.gear.GradeRules;
import org.epochsofgenesis.gear.GradeRules.Grade;

/**
 * Grades items a player crafts (GRD-001, GRD-002) and shows the grade. Only durability is applied so far;
 * the Smithing level is 0 until Project MMO is read, and machine/colony makers are not yet detectable.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class GradeEvents {
    private GradeEvents() {}

    @SubscribeEvent
    public static void onCrafted(PlayerEvent.ItemCraftedEvent event) {
        if (event.getEntity() instanceof ServerPlayer player) {
            var source = player.getRandom();
            grade(event.getCrafting(), player.getGameProfile().getName(), 0, new RandomGenerator() {
                @Override
                public long nextLong() {
                    return source.nextLong();
                }

                @Override
                public double nextDouble() {
                    return source.nextDouble();
                }
            });
        }
    }

    /** Grades a damageable stack once; returns the grade, or null when the stack is not gear or already graded. */
    public static Grade grade(ItemStack stack, String maker, int smithing, RandomGenerator random) {
        if (!stack.isDamageableItem() || stack.has(GradeComponents.GRADE.get())) {
            return null;
        }
        Grade grade = GradeRules.roll(GradeRules.Maker.PLAYER, smithing, random);
        stack.set(GradeComponents.GRADE.get(), new Graded(grade.name(), maker));
        int base = stack.getMaxDamage();
        stack.set(DataComponents.MAX_DAMAGE, Math.max(1, (int) Math.round(base * (1.0 + grade.durability))));
        return grade;
    }

    @SubscribeEvent
    public static void onTooltip(ItemTooltipEvent event) {
        Graded graded = event.getItemStack().get(GradeComponents.GRADE.get());
        if (graded != null) {
            event.getToolTip().add(Component.translatable("cdg.grade.line", Component.translatable("cdg.grade." + graded.grade().toLowerCase()), graded.maker()));
        }
    }
}
