package org.epochsofgenesis.gear;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.random.RandomGenerator;
import org.epochsofgenesis.gear.GradeRules.Grade;
import org.epochsofgenesis.gear.GradeRules.Maker;
import org.junit.jupiter.api.Test;

class GradeRulesTest {
    @Test
    void oddsMatchTheSpecAtTheKnots() {
        assertArrayEquals(new double[] {30, 60, 10, 0, 0}, GradeRules.odds(0), 1e-9);
        assertArrayEquals(new double[] {5, 45, 35, 14, 1}, GradeRules.odds(25), 1e-9);
        assertArrayEquals(new double[] {0, 20, 40, 30, 10}, GradeRules.odds(50), 1e-9);
    }

    @Test
    void oddsInterpolateAndClamp() {
        assertEquals(18.0, GradeRules.odds(12)[0], 1e-9); // 30 - 25 * 12 / 25
        assertArrayEquals(GradeRules.odds(50), GradeRules.odds(99), 1e-9);
        assertArrayEquals(GradeRules.odds(0), GradeRules.odds(-4), 1e-9);
        for (int level = 0; level <= 50; level++) {
            double sum = 0;
            for (double v : GradeRules.odds(level)) {
                sum += v;
            }
            assertEquals(100.0, sum, 1e-9);
        }
    }

    @Test
    void machinesAreCommonAndColonistsStopAtSuperior() {
        assertArrayEquals(new double[] {0, 100, 0, 0, 0}, GradeRules.oddsFor(Maker.MACHINE, 50), 1e-9);
        double[] colony = GradeRules.oddsFor(Maker.COLONY_BLACKSMITH, 50);
        assertEquals(0.0, colony[Grade.MASTERWORK.ordinal()], 1e-9);
        assertEquals(40.0, colony[Grade.SUPERIOR.ordinal()], 1e-9);
    }

    @Test
    void rollFollowsTheCumulativeOdds() {
        assertEquals(Grade.CRUDE, GradeRules.roll(Maker.PLAYER, 0, fixed(0.0)));
        assertEquals(Grade.COMMON, GradeRules.roll(Maker.PLAYER, 0, fixed(0.5)));
        assertEquals(Grade.FINE, GradeRules.roll(Maker.PLAYER, 0, fixed(0.95)));
        assertEquals(Grade.MASTERWORK, GradeRules.roll(Maker.PLAYER, 50, fixed(0.999)));
        assertEquals(Grade.SUPERIOR, GradeRules.roll(Maker.COLONY_BLACKSMITH, 50, fixed(0.999)));
        assertEquals(Grade.COMMON, GradeRules.roll(Maker.MACHINE, 50, fixed(0.999)));
    }

    @Test
    void gradeModifiersMatchTheSpec() {
        assertEquals(-0.25, Grade.CRUDE.durability, 0);
        assertEquals(0.15, Grade.MASTERWORK.damage, 0);
        assertEquals(-0.15, Grade.MASTERWORK.cooldown, 0);
        assertEquals(0.06, Grade.SUPERIOR.speed, 0);
    }

    private static RandomGenerator fixed(double value) {
        return new RandomGenerator() {
            @Override
            public long nextLong() {
                return 0;
            }

            @Override
            public double nextDouble() {
                return value;
            }
        };
    }
}
