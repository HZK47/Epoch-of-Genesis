package org.epochsofgenesis.item;

import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;

/** A realm gem: carries its realm and element and says so in its tooltip (GEM-002). */
public final class RealmGemItem extends Item {
    private final String realm;
    private final RealmGems.Element element;

    public RealmGemItem(String realm, RealmGems.Element element, Properties properties) {
        super(properties);
        this.realm = realm;
        this.element = element;
    }

    public String realm() {
        return realm;
    }

    public RealmGems.Element element() {
        return element;
    }

    @Override
    public void appendHoverText(ItemStack stack, TooltipContext context, List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable("cdg.gem.element." + element.key()).withStyle(ChatFormatting.AQUA));
    }
}
