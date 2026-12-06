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
/** Lodowa Wiedzma: salwa lodowych pociskow, klony (lodowe szkielety), mrozny cios. */
public class IceWitch extends SnowBoss {
    public IceWitch(EntityType<? extends Monster> type, Level level) {
        super(type, level, "lodowa_wiedzma", "Lodowa Wiedźma", BossEvent.BossBarColor.BLUE);
    }

    public static AttributeSupplier.Builder createAttributes() {
        return base(350, 0.25, 8, 6);
    }

    @Override
    protected void abilities(List<Ability> list) {
        list.add(new Ability("attack", 40, 16, 8, 3.5, t -> {
            slam(3.5, 8f, 1.0);
            t.setTicksFrozen(t.getTicksRequiredToFreeze() + 80);
        }));
        list.add(new Ability("summon_clones", 400, 30, 20, 30.0, t -> {
            sound(SoundEvents.EVOKER_PREPARE_SUMMON, 1.4f);
            summon(() -> EntityType.STRAY.create(level()), phaseTwo() ? 4 : 2,
                    m -> m.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(Items.BOW)));
        }));
        list.add(new Ability("cast", 60, 20, 10, 26.0, t -> volley(t, phaseTwo() ? 7 : 5, 4f, 0.12)));
    }

    @Override
    public boolean causeFallDamage(float distance, float multiplier, DamageSource source) {
        return false;
    }
}