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

    @Test
    void aValidSelectionWinsOverTheNextGate() {
        List<String> gates = List.of("a", "b", "c");
        assertEquals(2, RelayNetwork.choose(gates, "a", 2));
        assertEquals(1, RelayNetwork.choose(gates, "a", 0)); // selecting itself falls back to next
        assertEquals(1, RelayNetwork.choose(gates, "a", 9)); // stale index falls back to next
    }

    @Test
    void cyclingSkipsTheGateItself() {
        List<String> gates = List.of("a", "b", "c");
        assertEquals(2, RelayNetwork.cycle(gates, "a", -1)); // next is b, cycling moves on to c
        assertEquals(1, RelayNetwork.cycle(gates, "a", 2));  // wraps past a back to b
        assertEquals(-1, RelayNetwork.cycle(List.of("a"), "a", -1));
    }
}
