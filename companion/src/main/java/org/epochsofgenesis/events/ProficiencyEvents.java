package org.epochsofgenesis.events;

import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.item.AxeItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.MaceItem;
import net.minecraft.world.item.SwordItem;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.gear.ProficiencyRules;
import org.epochsofgenesis.gear.ProficiencyRules.Family;

/**
 * Weapon proficiency (PRF-001, PRF-002, AD-014): hits with a family weapon earn XP (1 per hit; armor stands
 * stand in for training dummies and stop at level 10) and the level adds damage. Attack speed, ability
 * cooldown, unlocked abilities and the shield-block bonus are not applied.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class ProficiencyEvents {
    private static final String KEY = "cdg_proficiency";

    private ProficiencyEvents() {}

    public static Family familyOf(ItemStack stack) {
        if (stack.getItem() instanceof SwordItem) {
            return Family.SWORD;
        }
        if (stack.getItem() instanceof AxeItem) {
            return Family.AXE;
        }
        if (stack.getItem() instanceof MaceItem) {
            return Family.MACE;
        }
        return null;
    }

    public static long xp(ServerPlayer player, Family family) {
        return player.getPersistentData().getCompound(KEY).getLong(family.name());
    }

    public static void setXp(ServerPlayer player, Family family, long xp) {
        CompoundTag all = player.getPersistentData().getCompound(KEY);
        all.putLong(family.name(), xp);
        player.getPersistentData().put(KEY, all);
    }

    @SubscribeEvent(priority = EventPriority.LOW)
    public static void onIncoming(LivingIncomingDamageEvent event) {
        if (event.getSource().getEntity() instanceof ServerPlayer player) {
            Family family = familyOf(player.getMainHandItem());
            if (family != null) {
                int level = ProficiencyRules.levelForXp(xp(player, family));
                event.setAmount((float) (event.getAmount() * (1.0 + ProficiencyRules.damageBonus(level))));
            }
        }
    }

    @SubscribeEvent
    public static void onDamaged(LivingDamageEvent.Post event) {
        if (event.getSource().getEntity() instanceof ServerPlayer player && event.getEntity() != player) {
            Family family = familyOf(player.getMainHandItem());
            if (family != null) {
                boolean real = !(event.getEntity() instanceof ArmorStand);
                setXp(player, family, ProficiencyRules.gain(xp(player, family), 1, real));
            }
        }
    }
}
