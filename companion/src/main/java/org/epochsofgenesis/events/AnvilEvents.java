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
        var menu = event.getPlayer().containerMenu;
        handle(event, menu instanceof org.epochsofgenesis.block.TierAnvilMenu tiered ? tiered.tier()
                : AnvilTiers.tierForMenu(menu.getClass().getName()));
    }

    /** The anvil rules for an anvil of the given ceiling tier. */
    public static void handle(AnvilUpdateEvent event, int tier) {
        if (event.getRight().is(org.epochsofgenesis.item.GadgetItems.BINDING_CHARTER.get())) {
            applyCharter(event, tier);
            return;
        }
        if (exceedsCeiling(event.getLeft(), event.getRight(), tier)
                || (bindingConflicts(event.getLeft(), event.getRight()) > 0
                        && org.epochsofgenesis.combat.BindingRitual.Outcome.OK != bindingGate(event.getLeft(), event.getRight(), tier))) {
            event.setCanceled(true);
        }
    }

    /** A Binding Charter on the right grants the left item one binding credit, on a Draconic or better anvil, for 30 levels. */
    private static void applyCharter(AnvilUpdateEvent event, int tier) {
        ItemStack left = event.getLeft();
        int held = org.epochsofgenesis.item.BindingMarks.credits(left) + org.epochsofgenesis.item.BindingMarks.bindings(left);
        if (left.isEmpty() || !org.epochsofgenesis.combat.BindingRitual.anvilAllowsRitual(tier)
                || held >= org.epochsofgenesis.combat.BindingRitual.MAX_BINDINGS) {
            event.setCanceled(true);
            return;
        }
        ItemStack out = left.copy();
        org.epochsofgenesis.item.BindingMarks.setCredits(out, org.epochsofgenesis.item.BindingMarks.credits(left) + 1);
        event.setOutput(out);
        event.setCost(org.epochsofgenesis.combat.BindingRitual.XP_LEVELS);
        event.setMaterialCost(1);
    }

    /** Records new bindings on the item when the player takes an anvil result that combined incompatible enchantments. */
    @SubscribeEvent
    public static void onAnvilRepair(net.neoforged.neoforge.event.entity.player.AnvilRepairEvent event) {
        if (event.getEntity().containerMenu instanceof org.epochsofgenesis.block.TierAnvilMenu) {
            event.setBreakChance(0.0F);
        }
        int added = bindingConflicts(event.getLeft(), event.getRight());
        if (added > 0) {
            org.epochsofgenesis.item.BindingMarks.setBindings(event.getOutput(),
                    org.epochsofgenesis.item.BindingMarks.bindings(event.getLeft()) + added);
            org.epochsofgenesis.item.BindingMarks.setCredits(event.getOutput(),
                    Math.max(0, org.epochsofgenesis.item.BindingMarks.credits(event.getLeft()) - added));
        }
    }

    /**
     * How many of the right-hand enchantments clash with one already on the left item (each one is a
     * binding under ANV-002). Enchantments that are compatible with everything on the item cost nothing.
     */
    public static int bindingConflicts(ItemStack left, ItemStack right) {
        ItemEnchantments onLeft = EnchantmentHelper.getEnchantmentsForCrafting(left);
        int conflicts = 0;
        for (Holder<Enchantment> incoming : EnchantmentHelper.getEnchantmentsForCrafting(right).keySet()) {
            for (Holder<Enchantment> existing : onLeft.keySet()) {
                if (!incoming.equals(existing) && !Enchantment.areCompatible(incoming, existing)) {
                    conflicts++;
                    break;
                }
            }
        }
        return conflicts;
    }

    /**
     * Whether the Binding Ritual allows these items to combine on an anvil of {@code tier}: the item must be
     * ritual-marked and the total of bindings may not pass three. XP, realm gem and bound spirit are checked
     * where they are taken, which is not built yet.
     */
    public static org.epochsofgenesis.combat.BindingRitual.Outcome bindingGate(ItemStack left, ItemStack right, int tier) {
        int total = org.epochsofgenesis.item.BindingMarks.bindings(left) + bindingConflicts(left, right);
        int conflicts = bindingConflicts(left, right);
        if (conflicts > org.epochsofgenesis.item.BindingMarks.credits(left)) {
            return org.epochsofgenesis.combat.BindingRitual.Outcome.ITEM_NOT_MARKED;
        }
        var outcome = org.epochsofgenesis.combat.BindingRitual.check(org.epochsofgenesis.item.BindingMarks.isMarked(left), tier,
                Math.max(0, total - 1), org.epochsofgenesis.combat.BindingRitual.XP_LEVELS, true, true);
        return outcome;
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
