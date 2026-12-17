package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.events.ToggleGadgets;

/**
 * A continuous utility gadget (GAD-006): activating it switches it on or off. While on it pays its per-second
 * FE and Heat through {@link ToggleGadgets}, and switches itself off if the cells run dry or the belt overheats.
 */
public abstract class ToggleGadgetItem extends Item implements BeltGadget {
    private final UtilityGadget gadget;

    protected ToggleGadgetItem(Properties properties, UtilityGadget gadget) {
        super(properties);
        this.gadget = gadget;
        ToggleGadgets.register(gadget, this);
    }

    public final UtilityGadget gadget() {
        return gadget;
    }

    /** Called once when the gadget switches on, and again after a relog while it is still on. */
    public abstract void apply(ServerPlayer user);

    /** Called every second while on, after the per-second cost was paid. */
    public void tickSecond(ServerPlayer user) {}

    /** Called when the gadget switches off, or the cells fail. */
    public abstract void remove(ServerPlayer user);

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        ItemStack stack = player.getItemInHand(hand);
        if (level.isClientSide || !(player instanceof ServerPlayer user)) {
            return InteractionResultHolder.sidedSuccess(stack, level.isClientSide);
        }
        return activate(user) ? InteractionResultHolder.consume(stack) : InteractionResultHolder.fail(stack);
    }

    @Override
    public boolean activate(ServerPlayer user) {
        boolean on = !ToggleGadgets.isOn(user, gadget);
        if (!ToggleGadgets.set(user, gadget, on)) {
            user.displayClientMessage(Component.translatable("cdg.toggle.no_power"), true);
            return false;
        }
        user.displayClientMessage(Component.translatable(on ? "cdg.toggle.on" : "cdg.toggle.off", Component.translatable(getDescriptionId())), true);
        return true;
    }
}
