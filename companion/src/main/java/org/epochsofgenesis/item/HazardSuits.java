package org.epochsofgenesis.item;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ArmorItem;
import net.minecraft.world.item.ArmorMaterial;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Rarity;
import net.minecraft.world.item.component.DyedItemColor;
import net.minecraft.world.item.crafting.Ingredient;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.registries.DeferredHolder;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;
import org.epochsofgenesis.combat.HazardKind;

/**
 * The eight Hazard Suits (AD-058): one chest-slot suit per {@link HazardKind}. A suit has no armour
 * value; while worn with at least {@link HazardSuitItem#DRAIN_FE_PER_SECOND} FE it counters its hazard
 * and draws that much each second. It reuses vanilla's leather armour layer, tinted per hazard.
 */
public final class HazardSuits {
    public static final DeferredRegister<ArmorMaterial> MATERIALS = DeferredRegister.create(Registries.ARMOR_MATERIAL, "cdg");

    public static final DeferredHolder<ArmorMaterial, ArmorMaterial> MATERIAL = MATERIALS.register("hazard_suit", () -> {
        Map<ArmorItem.Type, Integer> defense = new EnumMap<>(ArmorItem.Type.class);
        for (ArmorItem.Type type : ArmorItem.Type.values()) {
            defense.put(type, 0);
        }
        ResourceLocation leather = ResourceLocation.withDefaultNamespace("leather");
        return new ArmorMaterial(defense, 0, SoundEvents.ARMOR_EQUIP_LEATHER, () -> Ingredient.EMPTY,
                List.of(new ArmorMaterial.Layer(leather, "", true), new ArmorMaterial.Layer(leather, "_overlay", false)), 0.0F, 0.0F);
    });

    private static final Map<HazardKind, DeferredItem<Item>> SUITS = new EnumMap<>(HazardKind.class);

    static {
        int[] colors = {0xD8531C, 0x7FC8F0, 0x2E8F8A, 0x1F4E9C, 0x3A2A55, 0x6B2D8C, 0xE0B84A, 0x15111F};
        for (HazardKind kind : HazardKind.values()) {
            SUITS.put(kind, GadgetItems.ITEMS.register("hazard_suit_" + kind.name().toLowerCase(java.util.Locale.ROOT),
                    () -> new HazardSuitItem(kind, MATERIAL, new Item.Properties().stacksTo(1).rarity(Rarity.RARE)
                            .component(DataComponents.DYED_COLOR, new DyedItemColor(colors[kind.ordinal()], false)))));
        }
    }

    /** Horologe Circlet (AD-059): Temporal drift gear. */
    public static final DeferredItem<Item> HOROLOGE_CIRCLET = GadgetItems.ITEMS.register("horologe_circlet",
            () -> new HorologeCircletItem(MATERIAL, new Item.Properties().stacksTo(1).rarity(Rarity.RARE)
                    .component(DataComponents.DYED_COLOR, new DyedItemColor(0xC9A227, false))));

    /** Return Kit (AD-059): clears Temporal drift and returns the player to their respawn point. */
    public static final DeferredItem<Item> RETURN_KIT = GadgetItems.ITEMS.register("return_kit",
            () -> new ReturnKitItem(new Item.Properties().stacksTo(4).rarity(Rarity.UNCOMMON)));

    private HazardSuits() {}

    public static void register(IEventBus modBus) {
        MATERIALS.register(modBus);
    }

    public static Item item(HazardKind kind) {
        return SUITS.get(kind).get();
    }

    public static Iterable<DeferredItem<Item>> all() {
        return SUITS.values();
    }

    /** The suit worn in the chest slot, or empty when it is not a Hazard Suit. */
    public static ItemStack worn(ServerPlayer player) {
        ItemStack chest = player.getItemBySlot(EquipmentSlot.CHEST);
        return chest.getItem() instanceof HazardSuitItem ? chest : ItemStack.EMPTY;
    }

    /** True when the worn suit is {@code kind}'s and holds enough FE for one more second. */
    public static boolean powered(ServerPlayer player, HazardKind kind) {
        ItemStack suit = worn(player);
        return !suit.isEmpty() && ((HazardSuitItem) suit.getItem()).kind() == kind
                && suit.getOrDefault(GadgetCells.ENERGY.get(), 0) >= HazardSuitItem.DRAIN_FE_PER_SECOND;
    }

    /** Draws one second of FE from the worn suit. */
    public static void drain(ServerPlayer player) {
        ItemStack suit = worn(player);
        if (!suit.isEmpty()) {
            int stored = suit.getOrDefault(GadgetCells.ENERGY.get(), 0);
            suit.set(GadgetCells.ENERGY.get(), Math.max(0, stored - HazardSuitItem.DRAIN_FE_PER_SECOND));
        }
    }
}
