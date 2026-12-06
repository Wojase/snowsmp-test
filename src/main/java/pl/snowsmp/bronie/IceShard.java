package pl.snowsmp.bronie;

import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.projectile.ThrowableItemProjectile;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import pl.snowsmp.SnowSmp;

/** Lodowy odlamek z Berla Lodowej Wiedzmy: 7 obrazen, zamrozenie i spowolnienie. */
public class IceShard extends ThrowableItemProjectile {
    public IceShard(EntityType<? extends IceShard> type, Level level) {
        super(type, level);
    }

    public IceShard(Level level, LivingEntity owner) {
        super(SnowSmp.ICE_SHARD.get(), owner, level);
    }

    @Override
    protected Item getDefaultItem() {
        return Items.PRISMARINE_SHARD;
    }

    @Override
    protected double getDefaultGravity() {
        return 0.01;
    }

    @Override
    public void tick() {
        super.tick();
        if (level() instanceof ServerLevel sl && tickCount % 2 == 0) {
            sl.sendParticles(ParticleTypes.SNOWFLAKE, getX(), getY(), getZ(), 1, 0, 0, 0, 0);
        }
        if (!level().isClientSide && tickCount > 60) {
            discard();
        }
    }

    @Override
    protected void onHitEntity(EntityHitResult hit) {
        super.onHitEntity(hit);
        if (hit.getEntity() instanceof LivingEntity le && le != getOwner()) {
            if (le instanceof Player v && getOwner() instanceof Player a
                    && (SnowSmp.PVP == null || !SnowSmp.PVP.allowed(a, v))) {
                return;
            }
            le.hurt(damageSources().thrown(this, getOwner()), 7.0f);
            le.setTicksFrozen(Math.max(le.getTicksFrozen(), le.getTicksRequiredToFreeze() + 80));
            le.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, 60, 2), getOwner());
        }
    }

    @Override
    protected void onHit(HitResult result) {
        super.onHit(result);
        if (level() instanceof ServerLevel sl) {
            sl.sendParticles(ParticleTypes.ITEM_SNOWBALL, getX(), getY(), getZ(), 10, 0.1, 0.1, 0.1, 0.05);
            sl.playSound(null, blockPosition(), SoundEvents.GLASS_BREAK, SoundSource.PLAYERS, 0.6f, 1.6f);
            discard();
        }
    }
}
