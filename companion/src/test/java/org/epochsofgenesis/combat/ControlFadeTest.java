package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import org.junit.jupiter.api.Test;

class ControlFadeTest {
    private static final UUID A = new UUID(0L, 1L);
    private static final UUID B = new UUID(0L, 2L);
    private final ControlFade fade = new ControlFade(ControlFade.Config.DEFAULTS);

    @Test
    void chainStunFullThenHalfThenImmuneForFourSeconds() {
        assertEquals(100, fade.apply(A, 0, 100)); // first stun, 5 s
        assertEquals(50, fade.apply(A, 100, 100)); // second lasts half as long, ends at tick 150
        assertEquals(0, fade.apply(A, 150, 100)); // immune
        assertEquals(0, fade.apply(A, 229, 100)); // immune until 150 + 80
        assertEquals(100, fade.apply(A, 230, 100)); // a fresh chain
    }

    @Test
    void anOverlappingSecondEffectStillCountsAsTheNext() {
        assertEquals(100, fade.apply(A, 0, 100));
        assertEquals(50, fade.apply(A, 10, 100));
    }

    @Test
    void aLongPauseAfterTheFirstEffectStartsAFreshChain() {
        assertEquals(40, fade.apply(A, 0, 40)); // ends at 40, forgotten from tick 120
        assertEquals(50, fade.apply(A, 119, 100));
        assertEquals(40, fade.apply(B, 0, 40));
        assertEquals(100, fade.apply(B, 120, 100));
    }

    @Test
    void entitiesAreIndependent() {
        fade.apply(A, 0, 100);
        fade.apply(A, 100, 100);
        assertEquals(0, fade.apply(A, 150, 100));
        assertEquals(100, fade.apply(B, 150, 100));
    }

    @Test
    void halvingNeverRoundsDownToZeroAndZeroRequestsStayZero() {
        assertEquals(1, fade.apply(A, 0, 1));
        assertEquals(1, fade.apply(A, 1, 1));
        assertEquals(0, fade.apply(B, 0, 0));
    }

    @Test
    void forgetClearsAnEntitysChain() {
        fade.apply(A, 0, 100);
        fade.apply(A, 100, 100);
        fade.forget(A);
        assertEquals(100, fade.apply(A, 150, 100));
    }

    @Test
    void configIsValidated() {
        assertThrows(IllegalArgumentException.class, () -> new ControlFade.Config(0.0D, 80));
        assertThrows(IllegalArgumentException.class, () -> new ControlFade.Config(1.5D, 80));
        assertThrows(IllegalArgumentException.class, () -> new ControlFade.Config(0.5D, -1));
    }
}
