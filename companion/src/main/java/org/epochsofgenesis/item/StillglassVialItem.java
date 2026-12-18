package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.UseAnim;
import net.minecraft.world.level.Level;

/**
 * Stillglass Vial (AD-057): a drinkable consumable that counters the Temporal drift hazard meter for
 * {@link #WARD_SECONDS} seconds. The ward is stored as an expiry game tick in {@link #WARD_UNTIL_KEY}
 * on the player and read by {@code HazardEvents}.
 */
public final class StillglassVialItem extends Item {
    public static final String WARD_UNTIL_KEY = "cdg_stillglass_until";
    public static final int WARD_SECONDS = 600;
    private static final int DRINK_TICKS = 32;

    public StillglassVialItem(Properties properties) {
        super(properties);
    }

    /** True while the ward started by a vial has not expired at {@code gameTime}. */
    public static boolean wardActive(long wardUntil, long gameTime) {
        return wardUntil > gameTime;
    }

    @Override
    public UseAnim getUseAnimation(ItemStack stack) {
        return UseAnim.DRINK;
    }

    @Override
    public int getUseDuration(ItemStack stack, LivingEntity entity) {
        return DRINK_TICKS;
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        player.startUsingItem(hand);
        return InteractionResultHolder.consume(player.getItemInHand(hand));
    }

    @Override
    public ItemStack finishUsingItem(ItemStack stack, Level level, LivingEntity entity) {
        if (level.isClientSide || !(entity instanceof ServerPlayer player)) {
            return stack;
        }
        player.getPersistentData().putLong(WARD_UNTIL_KEY, level.getGameTime() + WARD_SECONDS * 20L);
        player.displayClientMessage(Component.translatable("cdg.stillglass.drunk", WARD_SECONDS / 60), true);
        if (!player.getAbilities().instabuild) {
            stack.shrink(1);
        }
        return stack;
    }
}
