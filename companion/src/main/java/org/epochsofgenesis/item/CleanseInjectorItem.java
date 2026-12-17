package org.epochsofgenesis.item;

import java.util.List;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.effect.MobEffectCategory;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import org.epochsofgenesis.combat.ChargePool;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.events.CdgGameplayEvents;

/**
 * Cleanse Injector (GAD-006): removes every harmful effect for 40k FE and 35 Heat. Three charges, one
 * comes back every 30 s. Held and used for now; the Gadget Belt activation input is not built yet.
 */
public final class CleanseInjectorItem extends Item implements BeltGadget {
    public static final int MAX_CHARGES = 3;
    public static final long RECHARGE_TICKS = 30L * 20L;
    static final String CHARGES_KEY = "cdg_cleanse_charges";
    static final String CLOCK_KEY = "cdg_cleanse_clock";

    public CleanseInjectorItem(Properties properties) {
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
        long now = user.level().getGameTime();
        CompoundTag data = user.getPersistentData();
        ChargePool pool = data.contains(CHARGES_KEY)
                ? new ChargePool(data.getInt(CHARGES_KEY), data.getLong(CLOCK_KEY), MAX_CHARGES, RECHARGE_TICKS)
                : ChargePool.full(MAX_CHARGES, RECHARGE_TICKS);
        if (!pool.canSpend(now)) {
            user.displayClientMessage(Component.translatable("cdg.cleanse.no_charge"), true);
            return false;
        }
        if (!CdgGameplayEvents.fireUtility(user, UtilityGadget.CLEANSE_INJECTOR)) {
            user.displayClientMessage(Component.translatable("cdg.cleanse.no_power"), true);
            return false;
        }
        ChargePool next = pool.spent(now);
        data.putInt(CHARGES_KEY, next.charges());
        data.putLong(CLOCK_KEY, next.lastTick());
        List<MobEffectInstance> harmful = user.getActiveEffects().stream()
                .filter(effect -> effect.getEffect().value().getCategory() == MobEffectCategory.HARMFUL).toList();
        harmful.forEach(effect -> user.removeEffect(effect.getEffect()));
        org.epochsofgenesis.events.HazardEvents.cleanse(user);
        user.displayClientMessage(Component.translatable("cdg.cleanse.done", harmful.size(), next.charges()), true);
        return true;
    }
}
