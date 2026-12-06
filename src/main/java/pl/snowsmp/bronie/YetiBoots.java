package pl.snowsmp.bronie;

import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.core.Holder;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.tags.BlockTags;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EquipmentSlotGroup;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.item.ArmorItem;
import net.minecraft.world.item.ArmorMaterial;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Rarity;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.item.component.ItemAttributeModifiers;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;

/** Futrzane Buty Yeti: +30% predkosci, na sniegu i lodzie jeszcze Szybkosc I, chodzenie po sypkim sniegu. */
public class YetiBoots extends ArmorItem {
    private static final ResourceLocation SPEED_ID = ResourceLocation.fromNamespaceAndPath("snowsmp", "buty_yeti_speed");
    private ItemAttributeModifiers cached;

    public YetiBoots(Holder<ArmorMaterial> material) {
        super(material, Type.BOOTS, new Properties().durability(Type.BOOTS.getDurability(37)).rarity(Rarity.EPIC));
    }

    @Override
    public ItemAttributeModifiers getDefaultAttributeModifiers() {
        if (cached == null) {
            cached = super.getDefaultAttributeModifiers().withModifierAdded(Attributes.MOVEMENT_SPEED,
                    new AttributeModifier(SPEED_ID, 0.30, AttributeModifier.Operation.ADD_MULTIPLIED_BASE), EquipmentSlotGroup.FEET);
        }
        return cached;
    }

    @Override
    public boolean canWalkOnPowderedSnow(ItemStack stack, LivingEntity wearer) {
        return true;
    }

    @Override
    public void inventoryTick(ItemStack stack, Level level, Entity entity, int slot, boolean selected) {
        if (level.isClientSide || level.getGameTime() % 20 != 0 || !(entity instanceof LivingEntity le)) {
            return;
        }
        if (le.getItemBySlot(net.minecraft.world.entity.EquipmentSlot.FEET) != stack) {
            return;
        }
        BlockState below = level.getBlockState(le.getBlockPosBelowThatAffectsMyMovement());
        BlockState at = level.getBlockState(le.blockPosition());
        if (below.is(BlockTags.ICE) || below.is(BlockTags.SNOW) || at.is(BlockTags.SNOW)) {
            le.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SPEED, 40, 0, true, false, true));
        }
    }

    @Override
    public void appendHoverText(ItemStack stack, TooltipContext ctx, List<Component> lines, TooltipFlag flag) {
        lines.add(Component.translatable("item.snowsmp.buty_yeti.lore0").withStyle(ChatFormatting.AQUA));
        lines.add(Component.translatable("item.snowsmp.buty_yeti.lore1").withStyle(ChatFormatting.GRAY, ChatFormatting.ITALIC));
        lines.add(Component.translatable("item.snowsmp.buty_yeti.boss").withStyle(ChatFormatting.GOLD));
    }
}
