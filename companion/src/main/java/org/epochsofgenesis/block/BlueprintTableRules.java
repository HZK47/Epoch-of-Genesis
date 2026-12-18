package org.epochsofgenesis.block;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;

/** Pure rules of the Blueprint Table (ITM-001, Era III, AD-066): which Structurize tools it hands out. */
public final class BlueprintTableRules {
    public static final int ERA = 3;
    /** Scan Tool then Build Tool (Structurize item ids, verified in structurize-1.0.840-1.21.1 lang and models). */
    public static final List<String> TOOLS = List.of("structurize:sceptersteel", "structurize:sceptergold");

    private BlueprintTableRules() {
    }

    /** The tools the player does not yet carry, in hand-out order. */
    public static List<String> missing(Set<String> carried) {
        List<String> out = new ArrayList<>();
        for (String id : TOOLS) {
            if (!carried.contains(id)) {
                out.add(id);
            }
        }
        return out;
    }
}
