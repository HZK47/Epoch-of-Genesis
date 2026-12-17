package org.epochsofgenesis.travel;

import java.util.List;
import net.blay09.mods.waystones.api.requirement.WarpRequirement;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.player.Player;

/** Refuses a jump into a realm the player has not yet entered on foot (TRV-008); otherwise defers to {@code inner}. */
public final class DiscoveryRequirement implements WarpRequirement {
    private final ResourceLocation destination;
    private final WarpRequirement inner;

    public DiscoveryRequirement(ResourceLocation destination, WarpRequirement inner) {
        this.destination = destination;
        this.inner = inner;
    }

    @Override
    public boolean canAfford(Player player) {
        return RealmDiscoveryData.hasVisited(player, destination) && (inner == null || inner.canAfford(player));
    }

    @Override
    public void consume(Player player) {
        if (inner != null) {
            inner.consume(player);
        }
    }

    @Override
    public void rollback(Player player) {
        if (inner != null) {
            inner.rollback(player);
        }
    }

    @Override
    public void appendHoverText(Player player, List<Component> tooltip) {
        if (inner != null) {
            inner.appendHoverText(player, tooltip);
        }
        if (!RealmDiscoveryData.hasVisited(player, destination)) {
            tooltip.add(Component.translatable("cdg.waystone.undiscovered"));
        }
    }

    @Override
    public boolean isEmpty() {
        return false;
    }
}
