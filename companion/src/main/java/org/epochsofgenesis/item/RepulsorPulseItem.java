package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.neoforged.neoforge.common.Tags;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.events.CdgGameplayEvents;

/**
 * Repulsor Pulse (GAD-006): knocks back every mob within 5 blocks for 25k FE and 35 Heat. Bosses are not pushed
 * (the design doc has them take posture damage instead, which is not built). Held and used for now.
 */
public final class RepulsorPulseItem extends Item implements BeltGadget {
    public static final double RADIUS_BLOCKS = 5.0D;
    public static final double STRENGTH = 1.2D;

    public RepulsorPulseItem(Properties properties) {
        super(properties);
    }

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
        Level level = user.level();
        if (!CdgGameplayEvents.fireUtility(user, UtilityGadget.REPULSOR_PULSE)) {
            user.displayClientMessage(Component.translatable("cdg.repulsor.no_power"), true);
            return false;
        }
        var box = user.getBoundingBox().inflate(RADIUS_BLOCKS);
        for (Mob mob : level.getEntitiesOfClass(Mob.class, box, m -> m.distanceToSqr(user) <= RADIUS_BLOCKS * RADIUS_BLOCKS
                && !m.getType().is(Tags.EntityTypes.BOSSES))) {
            push(user, mob);
        }
        return true;
    }

    private static void push(ServerPlayer user, LivingEntity target) {
        double dx = target.getX() - user.getX();
        double dz = target.getZ() - user.getZ();
        double length = Math.max(0.1D, Math.sqrt(dx * dx + dz * dz));
        target.push(dx / length * STRENGTH, 0.3D, dz / length * STRENGTH);
        target.hurtMarked = true;
    }
}
