package org.epochsofgenesis.block;

import java.lang.reflect.Method;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.Level;
import net.neoforged.fml.ModList;
import net.neoforged.neoforge.capabilities.BlockCapability;

/**
 * Reads Ars Nouveau's Source capability by reflection, so the mod needs no compile-time dependency on it
 * (ENG-003). Written against Ars Nouveau 5.14.0: {@code CapabilityRegistry.SOURCE_CAPABILITY} and
 * {@code ISourceCap.extractSource(int, boolean)}. Any failure disables the bridge instead of crashing.
 */
final class ArsSourceBridge {
    private static boolean broken;
    private static BlockCapability<Object, Direction> capability;
    private static Method extractSource;

    private ArsSourceBridge() {}

    @SuppressWarnings("unchecked")
    private static boolean ready() {
        if (broken || !ModList.get().isLoaded("ars_nouveau")) {
            return false;
        }
        if (capability == null) {
            try {
                Class<?> registry = Class.forName("com.hollingsworth.arsnouveau.setup.registry.CapabilityRegistry");
                capability = (BlockCapability<Object, Direction>) registry.getField("SOURCE_CAPABILITY").get(null);
                extractSource = Class.forName("com.hollingsworth.arsnouveau.api.source.ISourceCap")
                        .getMethod("extractSource", int.class, boolean.class);
            } catch (ReflectiveOperationException | LinkageError | ClassCastException e) {
                broken = true;
                return false;
            }
        }
        return true;
    }

    /** The Source store at {@code pos} seen from {@code side}, or null. */
    static SourceProvider find(Level level, BlockPos pos, Direction side) {
        if (!ready()) {
            return null;
        }
        Object source = level.getCapability(capability, pos, side);
        if (source == null) {
            return null;
        }
        return max -> {
            try {
                return (Integer) extractSource.invoke(source, max, false);
            } catch (ReflectiveOperationException | ClassCastException e) {
                broken = true;
                return 0;
            }
        };
    }
}
