package org.epochsofgenesis.events;

import java.util.Set;
import net.minecraft.core.Holder;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.enchantment.Enchantment;
import net.minecraft.world.item.enchantment.EnchantmentHelper;
import net.minecraft.world.item.enchantment.ItemEnchantments;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.AnvilUpdateEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.AnvilTiers;

/**
 * Enforces the vanilla Anvil's enchantment ceiling (ANV-001, Tier I). AD-009 raised registry maximums,
 * so vanilla merging would otherwise reach them; a result above the Anvil ceiling is refused. Higher
 * anvil tiers do not exist yet.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class AnvilEvents {
    private AnvilEvents() {}

    @SubscribeEvent
    public static void onAnvilUpdate(AnvilUpdateEvent event) {
        int tier = AnvilTiers.tierForMenu(event.getPlayer().containerMenu.getClass().getName());
        if (exceedsCeiling(event.getLeft(), event.getRight(), tier)) {
            event.setCanceled(true);
        }
    }

    /** After a table enchant, lowers any level above the world era's table ceiling (ENC-002). */
    @SubscribeEvent
    public static void onTableEnchant(net.neoforged.neoforge.event.entity.player.PlayerEnchantItemEvent event) {
        if (!(event.getEntity() instanceof net.minecraft.server.level.ServerPlayer player)) {
            return;
        }
        int tier = AnvilTiers.tableTier(org.epochsofgenesis.progression.EraData.get(player.server).era());
        clampToTier(event.getEnchantedItem(), tier);
    }

    /** Villagers sell vanilla-maximum enchantments only (ENC-002): wraps every listing of every profession. */
    @SubscribeEvent
    public static void onVillagerTrades(net.neoforged.neoforge.event.village.VillagerTradesEvent event) {
        for (var list : event.getTrades().values()) {
            list.replaceAll(AnvilEvents::capVillagerListing);
        }
    }

    /** A listing that returns the original offer with its result clamped to the vanilla Anvil ceiling. */
    public static net.minecraft.world.entity.npc.VillagerTrades.ItemListing capVillagerListing(
            net.minecraft.world.entity.npc.VillagerTrades.ItemListing original) {
        return (trader, random) -> {
            net.minecraft.world.item.trading.MerchantOffer offer = original.getOffer(trader, random);
            if (offer != null) {
                clampToTier(offer.getResult(), AnvilTiers.ANVIL);
            }
            return offer;
        };
    }

    /** Lowers every vanilla-namespace enchantment on the stack to the tier's ceiling. */
    public static void clampToTier(ItemStack stack, int tier) {
        EnchantmentHelper.updateEnchantments(stack, mutable -> {
            for (Holder<Enchantment> enchantment : Set.copyOf(mutable.keySet())) {
                String path = enchantment.unwrapKey()
                        .filter(k -> "minecraft".equals(k.location().getNamespace()))
                        .map(k -> k.location().getPath()).orElse("");
                int cap = AnvilTiers.cap(path, enchantment.value().getMaxLevel(), tier);
                if (mutable.getLevel(enchantment) > cap) {
                    mutable.set(enchantment, cap);
                }
            }
        });
    }

    /** True when merging {@code right} onto {@code left} would give any enchantment more than the tier allows. */
    public static boolean exceedsCeiling(ItemStack left, ItemStack right, int tier) {
        ItemEnchantments onRight = EnchantmentHelper.getEnchantmentsForCrafting(right);
        if (onRight.isEmpty()) {
            return false;
        }
        ItemEnchantments onLeft = EnchantmentHelper.getEnchantmentsForCrafting(left);
        Set<Holder<Enchantment>> keys = onRight.keySet();
        for (Holder<Enchantment> enchantment : keys) {
            int incoming = onRight.getLevel(enchantment);
            int result = AnvilTiers.merged(onLeft.getLevel(enchantment), incoming);
            String path = enchantment.unwrapKey()
                    .filter(k -> "minecraft".equals(k.location().getNamespace()))
                    .map(k -> k.location().getPath()).orElse("");
            int cap = AnvilTiers.cap(path, enchantment.value().getMaxLevel(), tier);
            if (result > cap) {
                return true;
            }
        }
        return false;
    }
}
