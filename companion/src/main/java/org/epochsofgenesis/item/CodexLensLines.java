package org.epochsofgenesis.item;

import java.util.ArrayList;
import java.util.List;

/** Pure formatting for the Codex Lens (ITM-001, Era II, AD-065): which tag ids to list and how many. */
public final class CodexLensLines {
    public static final int ERA = 2;
    public static final int MAX_TAGS = 6;

    private CodexLensLines() {
    }

    /** Sorted tag ids, capped at {@link #MAX_TAGS}; "minecraft:" tags are kept but sorted after other namespaces. */
    public static List<String> pickTags(List<String> tagIds) {
        List<String> sorted = new ArrayList<>(tagIds);
        sorted.sort((a, b) -> {
            boolean am = a.startsWith("minecraft:");
            boolean bm = b.startsWith("minecraft:");
            if (am != bm) {
                return am ? 1 : -1;
            }
            return a.compareTo(b);
        });
        return sorted.size() > MAX_TAGS ? new ArrayList<>(sorted.subList(0, MAX_TAGS)) : sorted;
    }

    /** Number of tags not shown. */
    public static int hidden(int total) {
        return Math.max(0, total - MAX_TAGS);
    }
}
