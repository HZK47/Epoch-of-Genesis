package org.epochsofgenesis.item;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.Rarity;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/** The sixteen realm gems, one per Eye-bearing realm (GEM-002), each with its realm's element (AD-040). */
public final class RealmGems {
    public enum Element { FIRE, FROST, SHOCK, ARCANE, VOID, TEMPORAL, SONIC;
        public String key() { return name().toLowerCase(Locale.ROOT); } }

    /**
     * Realm id to gem element, in the structure doc's realm-table order. The three realms the doc lists as
     * "Physical" (Tropics, Bumblezone, Abyss) are mapped by agent default, see AD-040.
     */
    public static final Map<String, Element> REALM_ELEMENTS = realmElements();

    public static final List<String> REALMS = List.copyOf(REALM_ELEMENTS.keySet());

    private RealmGems() {}

    private static Map<String, Element> realmElements() {
        Map<String, Element> m = new LinkedHashMap<>();
        m.put("nether", Element.FIRE);
        m.put("aether", Element.SHOCK);
        m.put("tropics", Element.ARCANE);
        m.put("undergarden", Element.VOID);
        m.put("twilight_forest", Element.ARCANE);
        m.put("iceika", Element.FROST);
        m.put("bumblezone", Element.SONIC);
        m.put("chrono_dawn", Element.TEMPORAL);
        m.put("otherside", Element.SONIC);
        m.put("arcana", Element.ARCANE);
        m.put("divine_twilight", Element.ARCANE);
        m.put("abyss", Element.FROST);
        m.put("eternal_starlight", Element.SHOCK);
        m.put("voidscape", Element.VOID);
        m.put("vethea", Element.ARCANE);
        m.put("astral", Element.SHOCK);
        return java.util.Collections.unmodifiableMap(m);
    }

    public static List<DeferredItem<RealmGemItem>> register(DeferredRegister.Items items) {
        return REALM_ELEMENTS.entrySet().stream()
                .map(entry -> items.register(entry.getKey() + "_gem",
                        () -> new RealmGemItem(entry.getKey(), entry.getValue(), new Item.Properties().rarity(Rarity.RARE))))
                .toList();
    }
}
