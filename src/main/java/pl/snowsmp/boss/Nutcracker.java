package pl.snowsmp.boss;

import java.util.List;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.BossEvent;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.monster.Monster;
import net.minecraft.world.level.Level;
import pl.snowsmp.SnowSmp;

/** Dziadek do Orzechow (final): ciecie szabla, chapniecie szczeka, furia w drugiej fazie z armia elfow. */
public class Nutcracker extends SnowBoss {
    private boolean raged;

    public Nutcracker(EntityType<? extends Monster> type, Level level) {
        super(type, level, "dziadek_do_orzechow", "Dziadek do Orzechów", BossEvent.BossBarColor.YELLOW);
    }

    public static AttributeSupplier.Builder createAttributes() {
        return base(650, 0.27, 14, 12);
    }

    @Override
    public void addAdditionalSaveData(net.minecraft.nbt.CompoundTag tag) {
        super.addAdditionalSaveData(tag);
        tag.putBoolean("SnowRaged", raged);
    }

    @Override
    public void readAdditionalSaveData(net.minecraft.nbt.CompoundTag tag) {
        super.readAdditionalSaveData(tag);
        raged = tag.getBoolean("SnowRaged");
    }

    @Override
    protected String walkAnim() {
        return "march";
    }

    @Override
    protected boolean canUse(Ability ability) {
        return !ability.anim().equals("phase2_rage") || (phaseTwo() && !raged);
    }

    @Override
    protected void abilities(List<Ability> list) {
        list.add(new Ability("phase2_rage", 20, 50, 25, 60.0, t -> {
            raged = true;
            sound(SoundEvents.RAVAGER_ROAR, 1.3f);
            addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SPEED, 20 * 600, 1));
            addEffect(new MobEffectInstance(MobEffects.DAMAGE_BOOST, 20 * 600, 1));
            summon(() -> SnowSmp.ELF_GOBLIN.get().create(level()), 5, m -> {});
        }));
        list.add(new Ability("jaw_chomp", 90, 20, 10, 3.0, t -> {
            t.hurt(damageSources().mobAttack(this), 18f);
            t.addEffect(new MobEffectInstance(MobEffects.CONFUSION, 100, 0));
            sound(SoundEvents.EVOKER_FANGS_ATTACK, 0.7f);
        }));
        list.add(new Ability("sabre_attack", 35, 22, 13, 4.5, t -> slam(4.5, 14f, 1.2)));
    }
}