package org.epochsofgenesis.combat;

import java.util.List;

/** CAP-012 (AD-072): the FE a spawner pays per spawn, taken from one nearby energy source. Pure. */
public final class SpawnerToll {
    /** An energy source that can be asked to extract. */
    public interface Source {
        int extract(int fe, boolean simulate);
    }

    private SpawnerToll() {
    }

    /** True when {@code cost} FE was taken in full from the first source able to give it; cost 0 is free. */
    public static boolean pay(List<? extends Source> sources, int cost) {
        if (cost <= 0) {
            return true;
        }
        for (Source source : sources) {
            if (source.extract(cost, true) >= cost) {
                return source.extract(cost, false) >= cost;
            }
        }
        return false;
    }
}
