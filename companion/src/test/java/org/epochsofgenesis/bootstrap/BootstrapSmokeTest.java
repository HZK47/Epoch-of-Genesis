package org.epochsofgenesis.bootstrap;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

/** Infrastructure smoke test; does not exercise gameplay. */
final class BootstrapSmokeTest {
    @Test void javaToolchainRunsPureTests() { assertEquals(21, Runtime.version().feature()); }
}
