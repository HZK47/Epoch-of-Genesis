package org.epochsofgenesis.combat;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/**
 * BOS-004: story-boss arenas as configured boxes. A player who would die inside one is returned to its entrance
 * instead, and the hostile mobs inside are cleared so the boss resets. Pure model; the NeoForge adapter is
 * {@code BossArenaEvents}.
 *
 * <p>Entry format: {@code id|dimension|minX,minY,minZ|maxX,maxY,maxZ|entranceX,entranceY,entranceZ}.
 */
public final class BossArenas {
    /** One arena. Bounds are inclusive block coordinates. */
    public record Arena(String id, String dimension, int minX, int minY, int minZ, int maxX, int maxY, int maxZ,
            double entranceX, double entranceY, double entranceZ) {
        public boolean contains(String dim, double x, double y, double z) {
            return dimension.equals(dim) && x >= minX && x < maxX + 1 && y >= minY && y < maxY + 1
                    && z >= minZ && z < maxZ + 1;
        }
    }

    private final List<Arena> arenas;

    public BossArenas(List<Arena> arenas) {
        this.arenas = List.copyOf(arenas);
    }

    /** Parses config entries, skipping malformed ones. */
    public static BossArenas parse(List<? extends String> entries) {
        List<Arena> out = new ArrayList<>();
        for (String entry : entries) {
            Arena a = parseOne(entry);
            if (a != null) {
                out.add(a);
            }
        }
        return new BossArenas(out);
    }

    static Arena parseOne(String entry) {
        if (entry == null) {
            return null;
        }
        String[] parts = entry.split("\\|");
        if (parts.length != 5 || parts[0].isBlank() || parts[1].isBlank()) {
            return null;
        }
        try {
            double[] lo = triple(parts[2]);
            double[] hi = triple(parts[3]);
            double[] in = triple(parts[4]);
            return new Arena(parts[0].trim(), parts[1].trim(),
                    (int) Math.min(lo[0], hi[0]), (int) Math.min(lo[1], hi[1]), (int) Math.min(lo[2], hi[2]),
                    (int) Math.max(lo[0], hi[0]), (int) Math.max(lo[1], hi[1]), (int) Math.max(lo[2], hi[2]),
                    in[0], in[1], in[2]);
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private static double[] triple(String s) {
        String[] p = s.split(",");
        if (p.length != 3) {
            throw new NumberFormatException(s);
        }
        return new double[] {Double.parseDouble(p[0].trim()), Double.parseDouble(p[1].trim()),
                Double.parseDouble(p[2].trim())};
    }

    public Optional<Arena> at(String dimension, double x, double y, double z) {
        for (Arena a : arenas) {
            if (a.contains(dimension, x, y, z)) {
                return Optional.of(a);
            }
        }
        return Optional.empty();
    }

    public int size() {
        return arenas.size();
    }
}
