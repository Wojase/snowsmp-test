package pl.snowsmp.boss;

import java.util.List;
import net.minecraft.network.chat.Component;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.BossEvent;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.monster.Monster;
import net.minecraft.world.entity.monster.Zombie;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
/** Yeti: uderzenie w ziemie, ryk oslabiajacy, rzut glazem. */
public class Yeti extends SnowBoss {
    public Yeti(EntityType<? extends Monster> type, Level level) {
        super(type, level, "yeti", "Yeti", BossEvent.BossBarColor.BLUE);
    }

    public static AttributeSupplier.Builder createAttributes() {
        return base(400, 0.27, 14, 8);
    }

    @Override
    protected void abilities(List<Ability> list) {
        list.add(new Ability("attack_slam", 40, 20, 10, 4.5, t -> slam(6.0, 14f, 1.6)));
        list.add(new Ability("roar", 300, 40, 12, 20.0, t -> {
            sound(SoundEvents.RAVAGER_ROAR, 0.7f);
            effectNear(14.0, MobEffects.MOVEMENT_SLOWDOWN, 100, 2);
            effectNear(14.0, MobEffects.WEAKNESS, 100, 0);
        }));
        list.add(new Ability("throw_boulder", 120, 30, 18, 32.0, t -> volley(t, phaseTwo() ? 3 : 1, 12f, 0.15)));
    }
}