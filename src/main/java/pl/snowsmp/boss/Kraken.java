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
/** Kraken: stoi w basenie, uderzenie mackami, chwyt, zanurzenie (nietykalny + leczenie). */
public class Kraken extends SnowBoss {
    public Kraken(EntityType<? extends Monster> type, Level level) {
        super(type, level, "kraken", "Kraken", BossEvent.BossBarColor.GREEN);
    }

    public static AttributeSupplier.Builder createAttributes() {
        return base(500, 0.0, 14, 10).add(net.minecraft.world.entity.ai.attributes.Attributes.KNOCKBACK_RESISTANCE, 1.0);
    }

    @Override
    protected boolean hasWalk() {
        return false;
    }

    @Override
    protected void abilities(List<Ability> list) {
        list.add(new Ability("attack_slam", 50, 24, 12, 9.0, t -> slam(9.0, 12f, 1.8)));
        list.add(new Ability("grab", 140, 36, 14, 22.0, t -> {
            pull(t, 2.0);
            t.hurt(damageSources().mobAttack(this), 6f);
            t.addEffect(new net.minecraft.world.effect.MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, 80, 3));
        }));
        list.add(new Ability("submerge", 300, 60, 5, 40.0, t -> heal(30f)));
    }

    @Override
    public boolean hurt(DamageSource source, float amount) {
        if (inAction("submerge")) {
            return false;
        }
        return super.hurt(source, amount);
    }

    @Override
    public void baseTick() {
        super.baseTick();
        setAirSupply(getMaxAirSupply());
    }

    @Override
    public boolean isPushedByFluid() {
        return false;
    }
}