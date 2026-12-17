package org.epochsofgenesis.item;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.UseAnim;
import net.minecraft.world.level.Level;
import org.epochsofgenesis.progression.EraData;

/**
 * Prospector's Draught (DRA-001): a drinkable item per {@link ProspectorDraught.Tier}. Drinking is
 * refused before the tier's era and while the shared three-minute lockout runs. The effect is recorded
 * as an expiry tick on the player ({@link #ACTIVE_UNTIL_KEY}); the client-side ore highlight (DRA-002)
 * reads it and is not built yet.
 */
public final class ProspectorDraughtItem extends Item {
    /** One lockout for every draught, shared by all tiers. */
    public static final ProspectorDraught LOCKOUT = new ProspectorDraught();
    public static final String ACTIVE_UNTIL_KEY = "cdg_draught_until";
    public static final String ACTIVE_TIER_KEY = "cdg_draught_tier";
    private static final int DRINK_TICKS = 32;

    private final ProspectorDraught.Tier tier;

    public ProspectorDraughtItem(ProspectorDraught.Tier tier, Properties properties) {
        super(properties);
        this.tier = tier;
    }

    public ProspectorDraught.Tier tier() {
        return tier;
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
        ItemStack stack = player.getItemInHand(hand);
        if (!level.isClientSide && !canDrink(player, level)) {
            return InteractionResultHolder.fail(stack);
        }
        player.startUsingItem(hand);
        return InteractionResultHolder.consume(stack);
    }

    @Override
    public ItemStack finishUsingItem(ItemStack stack, Level level, LivingEntity entity) {
        if (level.isClientSide || !(entity instanceof ServerPlayer player)) {
            return stack;
        }
        if (!canDrink(player, level) || !LOCKOUT.drink(player.getUUID(), level.getGameTime())) {
            return stack;
        }
        long until = level.getGameTime() + (long) tier.durationSeconds * 20L;
        player.getPersistentData().putLong(ACTIVE_UNTIL_KEY, until);
        player.getPersistentData().putString(ACTIVE_TIER_KEY, tier.name());
        player.displayClientMessage(Component.translatable("cdg.draught.drunk", tier.durationSeconds), true);
        if (!player.getAbilities().instabuild) {
            stack.shrink(1);
        }
        return stack;
    }

    /** Era gate and lockout check; tells the player why a refusal happened. */
    private boolean canDrink(Player player, Level level) {
        if (!(level instanceof ServerLevel serverLevel) || !(player instanceof ServerPlayer sp)) {
            return true;
        }
        if (EraData.get(serverLevel.getServer()).era() < tier.era) {
            sp.displayClientMessage(Component.translatable("cdg.draught.too_early", tier.era), true);
            return false;
        }
        if (!LOCKOUT.canDrink(player.getUUID(), level.getGameTime())) {
            sp.displayClientMessage(Component.translatable("cdg.draught.cooldown"), true);
            return false;
        }
        return true;
    }
}
