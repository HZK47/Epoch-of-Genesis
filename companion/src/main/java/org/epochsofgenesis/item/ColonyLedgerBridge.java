package org.epochsofgenesis.item;

import com.minecolonies.api.IMinecoloniesAPI;
import com.minecolonies.api.colony.IColony;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;

/** The only class that touches the MineColonies API; loaded only when that mod is present (AD-062). */
final class ColonyLedgerBridge {
    private ColonyLedgerBridge() {}

    /** One line per colony in this dimension that the player owns. */
    static List<String> linesFor(ServerLevel level, ServerPlayer player) {
        List<String> lines = new ArrayList<>();
        for (IColony colony : IMinecoloniesAPI.getInstance().getColonyManager().getColonies(level)) {
            if (!player.getUUID().equals(colony.getPermissions().getOwner())) {
                continue;
            }
            BlockPos centre = colony.getCenter();
            lines.add(ColonyLedgerLines.line(colony.getName(), colony.getID(), colony.getCitizenManager().getCurrentCitizenCount(),
                    colony.getCitizenManager().getMaxCitizens(), centre.getX(), centre.getY(), centre.getZ()));
        }
        return lines;
    }
}
