package org.epochsofgenesis.travel;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class RelayNetworkTest {
    @Test
    void cyclesThroughOtherGates() {
        List<String> gates = List.of("a", "b", "c");
        assertEquals(1, RelayNetwork.next(gates, "a"));
        assertEquals(0, RelayNetwork.next(gates, "c"));
    }

    @Test
    void aLoneOrUnknownGateHasNoDestination() {
        assertEquals(-1, RelayNetwork.next(List.of("a"), "a"));
        assertEquals(-1, RelayNetwork.next(List.of("a", "b"), "z"));
    }
}
