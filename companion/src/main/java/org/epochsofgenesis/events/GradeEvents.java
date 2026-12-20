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
 * Grades weapons, tools and armour a player crafts (GRD-001, GRD-002) and shows the grade. Durability,
 * attack damage and attack speed are applied (armour only durability); cooldown is not;
 * the Smithing level comes from Project MMO when it is installed (else 0), and machine/colony makers are not yet detectable.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class GradeEvents {
    private GradeEvents() {}

    @SubscribeEvent
    public static void onCrafted(PlayerEvent.ItemCraftedEvent event) {
        if (event.getEntity() instanceof ServerPlayer player) {
            var source = player.getRandom();
            grade(event.getCrafting(), player.getGameProfile().getName(), smithingLevel(player), new RandomGenerator() {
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

    private static java.lang.reflect.Method pmmoGetLevel;
    private static boolean pmmoLooked;

    /** True when Project MMO's level lookup resolved, so the Smithing read can work; logs the result once at server start. */
    @SubscribeEvent
    public static void onServerStarted(net.neoforged.neoforge.event.server.ServerStartedEvent event) {
        smithingLevel(null);
        org.slf4j.LoggerFactory.getLogger("cdg_core").info("Project MMO Smithing read available: {}", pmmoGetLevel != null);
    }

    /** Project MMO "smithing" level of the player (APIUtils.getLevel), read by reflection; 0 when the mod is absent. */
    static int smithingLevel(ServerPlayer player) {
        try {
            if (!pmmoLooked) {
                pmmoLooked = true;
                pmmoGetLevel = Class.forName("harmonised.pmmo.api.APIUtils")
                        .getMethod("getLevel", String.class, net.minecraft.world.entity.player.Player.class);
            }
            if (pmmoGetLevel == null) {
                return 0;
            }
            return (int) Math.max(0L, Math.min(1000L, (Long) pmmoGetLevel.invoke(null, "smithing", player)));
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) {
            return 0;
        }
    }

    /** Grades a damageable stack once; returns the grade, or null when the stack is not gear or already graded. */
    public static Grade grade(ItemStack stack, String maker, int smithing, RandomGenerator random) {
        // Weapons, tools and armour only: damageable items that carry attribute modifiers of their own.
        if (!stack.isDamageableItem() || stack.has(GradeComponents.GRADE.get())
                || stack.getAttributeModifiers().modifiers().isEmpty()) {
            return null;
        }
        Grade grade = GradeRules.roll(GradeRules.Maker.PLAYER, smithing, random);
        stack.set(GradeComponents.GRADE.get(), new Graded(grade.name(), maker));
        int base = stack.getMaxDamage();
        stack.set(DataComponents.MAX_DAMAGE, Math.max(1, (int) Math.round(base * (1.0 + grade.durability))));
        applyAttributeScaling(stack, grade);
        return grade;
    }

    /** Scales attack damage and attack speed of weapons and tools by the grade (cooldown not applied). */
    private static void applyAttributeScaling(ItemStack stack, Grade grade) {
        if (grade.damage == 0.0 && grade.speed == 0.0) {
            return;
        }
        var modifiers = stack.getAttributeModifiers();
        var builder = net.minecraft.world.item.component.ItemAttributeModifiers.builder();
        boolean mainHandDamage = false;
        for (var entry : modifiers.modifiers()) {
            builder.add(entry.attribute(), entry.modifier(), entry.slot());
            mainHandDamage |= entry.attribute().is(net.minecraft.world.entity.ai.attributes.Attributes.ATTACK_DAMAGE);
        }
        if (mainHandDamage) {
            builder.add(net.minecraft.world.entity.ai.attributes.Attributes.ATTACK_DAMAGE,
                    new net.minecraft.world.entity.ai.attributes.AttributeModifier(
                            net.minecraft.resources.ResourceLocation.fromNamespaceAndPath("cdg", "grade_damage"),
                            grade.damage, net.minecraft.world.entity.ai.attributes.AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL),
                    net.minecraft.world.entity.EquipmentSlotGroup.MAINHAND);
            builder.add(net.minecraft.world.entity.ai.attributes.Attributes.ATTACK_SPEED,
                    new net.minecraft.world.entity.ai.attributes.AttributeModifier(
                            net.minecraft.resources.ResourceLocation.fromNamespaceAndPath("cdg", "grade_speed"),
                            grade.speed, net.minecraft.world.entity.ai.attributes.AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL),
                    net.minecraft.world.entity.EquipmentSlotGroup.MAINHAND);
        }
        stack.set(DataComponents.ATTRIBUTE_MODIFIERS, builder.build());
    }

    @SubscribeEvent
    public static void onTooltip(ItemTooltipEvent event) {
        Graded graded = event.getItemStack().get(GradeComponents.GRADE.get());
        if (graded != null) {
            event.getToolTip().add(Component.translatable("cdg.grade.line", Component.translatable("cdg.grade." + graded.grade().toLowerCase()), graded.maker()));
        }
    }
}
