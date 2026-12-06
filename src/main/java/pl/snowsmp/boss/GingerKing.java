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
/** Piernikowy Krol: cios berlem, armia pierniczkow. */
public class GingerKing extends SnowBoss {
    public GingerKing(EntityType<? extends Monster> type, Level level) {
        super(type, level, "piernikowy_krol", "Piernikowy Król", BossEvent.BossBarColor.YELLOW);
    }

    public static AttributeSupplier.Builder createAttributes() {
        return base(450, 0.26, 11, 8);
    }

    @Override
    protected void abilities(List<Ability> list) {
        list.add(new Ability("attack", 35, 16, 8, 4.0, t -> slam(4.0, 11f, 1.0)));
        list.add(new Ability("summon_army", 420, 40, 25, 30.0, t -> {
            sound(SoundEvents.EVOKER_PREPARE_SUMMON, 0.8f);
            summon(() -> EntityType.ZOMBIE.create(level()), phaseTwo() ? 6 : 4, m -> {
                ((Zombie) m).setBaby(true);
                m.setCustomName(Component.literal("Pierniczek"));
                m.setItemSlot(EquipmentSlot.HEAD, new ItemStack(Items.CARVED_PUMPKIN));
            });
        }));
    }
}