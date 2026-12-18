package org.epochsofgenesis.item;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ColonyLedgerLinesTest {
    @Test void aLineNamesTheColonyItsCitizensAndItsCentre() {
        assertEquals(" #3 Newhaven: 12/20 citizens at 100 64 -50", ColonyLedgerLines.line("Newhaven", 3, 12, 20, 100, 64, -50));
    }
}
