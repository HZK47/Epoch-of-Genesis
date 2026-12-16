package org.epochsofgenesis.travel;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import org.epochsofgenesis.travel.RiftAnchorRules.Result;
import org.junit.jupiter.api.Test;

class RelayAndRiftRulesTest {
    private static final UUID P = new UUID(0L, 1L);
    private static final UUID Q = new UUID(0L, 2L);

    @Test
    void crossDimensionRelayJumpCostsFourTimesTheSameDistance() {
        RelayGateRules relay = new RelayGateRules(RelayGateRules.Config.DEFAULTS);
        RelayGateRules.Cost same = relay.price(1000, false);
        RelayGateRules.Cost across = relay.price(1000, true);
        assertEquals(4L * same.feCost(), across.feCost());
        assertEquals(60, same.cooldownSeconds());
        assertEquals(120, across.cooldownSeconds());
    }

    @Test
    void relayConfigAndInputAreValidated() {
        assertThrows(IllegalArgumentException.class, () -> new RelayGateRules.Config(-1, 4, 60, 60));
        assertThrows(IllegalArgumentException.class, () -> new RelayGateRules.Config(2, 0, 60, 60));
        RelayGateRules relay = new RelayGateRules(RelayGateRules.Config.DEFAULTS);
        assertThrows(IllegalArgumentException.class, () -> relay.price(-1, false));
        assertThrows(IllegalArgumentException.class, () -> relay.price(Double.POSITIVE_INFINITY, false));
    }

    @Test
    void secondRiftAnchorIsRefusedButOtherPlayersMayHaveTheirOwn() {
        RiftAnchorRules rift = new RiftAnchorRules(RiftAnchorRules.Config.DEFAULTS);
        assertEquals(Result.OK, rift.place(P));
        assertEquals(Result.SECOND_ANCHOR_REFUSED, rift.place(P));
        assertEquals(Result.OK, rift.place(Q));
        rift.remove(P);
        assertEquals(Result.OK, rift.place(P));
    }

    @Test
    void riftJumpEnforcesTenMinuteCooldownAndOneGigaFe() {
        RiftAnchorRules rift = new RiftAnchorRules(RiftAnchorRules.Config.DEFAULTS);
        long gfe = 1_000_000_000L;
        assertEquals(Result.NO_ANCHOR, rift.jump(P, 0, gfe));
        rift.place(P);
        assertEquals(Result.NOT_ENOUGH_FE, rift.jump(P, 0, gfe - 1));
        assertEquals(Result.OK, rift.jump(P, 0, gfe));
        assertEquals(Result.ON_COOLDOWN, rift.jump(P, 12_000 - 1, 10 * gfe));
        assertEquals(Result.OK, rift.jump(P, 12_000, gfe));
        assertEquals(gfe, rift.feePerJump());
    }

    @Test
    void aRefusedJumpDoesNotStartTheCooldown() {
        RiftAnchorRules rift = new RiftAnchorRules(RiftAnchorRules.Config.DEFAULTS);
        rift.place(P);
        assertEquals(Result.NOT_ENOUGH_FE, rift.jump(P, 0, 0));
        assertEquals(Result.OK, rift.jump(P, 1, 1_000_000_000L));
    }
}
