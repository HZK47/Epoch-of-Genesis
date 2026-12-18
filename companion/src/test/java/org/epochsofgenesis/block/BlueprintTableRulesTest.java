package org.epochsofgenesis.block;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class BlueprintTableRulesTest {
    @Test
    void handsOutOnlyWhatIsMissing() {
        assertEquals(BlueprintTableRules.TOOLS, BlueprintTableRules.missing(Set.of()));
        assertEquals(List.of("structurize:sceptergold"), BlueprintTableRules.missing(Set.of("structurize:sceptersteel")));
        assertEquals(List.of(), BlueprintTableRules.missing(Set.copyOf(BlueprintTableRules.TOOLS)));
    }
}
