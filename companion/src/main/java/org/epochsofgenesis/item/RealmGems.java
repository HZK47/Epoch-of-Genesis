package org.epochsofgenesis.item;

import java.util.List;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.Rarity;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/** The sixteen realm gems, one per Eye-bearing realm (GEM-002). Elements and socketing are not built yet. */
public final class RealmGems {
    /** Realm ids as named in the structure doc's realm table. */
    public static final List<String> REALMS = List.of("nether", "aether", "tropics", "undergarden", "twilight_forest",
            "iceika", "bumblezone", "chrono_dawn", "otherside", "arcana", "divine_twilight", "abyss",
            "eternal_starlight", "voidscape", "vethea", "astral");

    private RealmGems() {}

    public static List<DeferredItem<Item>> register(DeferredRegister.Items items) {
        return REALMS.stream()
                .map(realm -> items.registerSimpleItem(realm + "_gem", new Item.Properties().rarity(Rarity.RARE)))
                .toList();
    }
}
