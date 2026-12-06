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
/** Krampus: ciecie pazurami, przyciaganie lancuchem. */
public class Krampus extends SnowBoss {
    public Krampus(EntityType<? extends Monster> type, Level level) {
        super(type, level, "krampus", "Krampus", BossEvent.BossBarColor.PURPLE);
    }

    public static AttributeSupplier.Builder createAttributes() {
        return base(450, 0.29, 12, 10);
    }

    @Override
    protected void abilities(List<Ability> list) {
        list.add(new Ability("attack_swipe", 40, 16, 8, 4.0, t -> {
            slam(4.5, 12f, 0.8);
            effectNear(4.5, MobEffects.WEAKNESS, 80, 0);
        }));
        list.add(new Ability("chain_grab", 160, 30, 12, 18.0, t -> {
            sound(SoundEvents.CHAIN_BREAK, 0.6f);
            pull(t, 1.8);
            t.hurt(damageSources().mobAttack(this), 4f);
            t.addEffect(new net.minecraft.world.effect.MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, 60, 2));
        }));
    }
}