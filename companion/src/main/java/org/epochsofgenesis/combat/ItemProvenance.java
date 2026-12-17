package org.epochsofgenesis.combat;

import java.util.Locale;
import java.util.Optional;

/**
 * Pure provenance model (PVP-010): replicated and synthetic items carry a tag so tournaments can
 * ban them. The tag is stored under {@link #TAG_KEY} in the item's custom data; untagged items
 * are treated as natural. Parsing is strict so a malformed tag never silently reads as natural.
 */
public enum ItemProvenance {
    NATURAL, REPLICATED, SYNTHETIC;

    public static final String TAG_KEY = "cdg_provenance";

    public String tagValue() {
        return name().toLowerCase(Locale.ROOT);
    }

    /** Replicated and synthetic items are barred from tournaments. */
    public boolean tournamentLegal() {
        return this == NATURAL;
    }

    /** @param raw the stored tag value, or null if the item has no tag. */
    public static Optional<ItemProvenance> parse(String raw) {
        if (raw == null) {
            return Optional.of(NATURAL);
        }
        for (ItemProvenance p : values()) {
            if (p.tagValue().equals(raw)) {
                return Optional.of(p);
            }
        }
        return Optional.empty();
    }

    /**
     * Provenance of a crafted result: the worst of the inputs, so copying a replicated item can
     * never launder it back to natural.
     */
    public static ItemProvenance combine(ItemProvenance a, ItemProvenance b) {
        return a.ordinal() >= b.ordinal() ? a : b;
    }
}
