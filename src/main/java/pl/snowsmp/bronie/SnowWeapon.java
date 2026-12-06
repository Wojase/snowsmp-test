package pl.snowsmp.bronie;

import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Rarity;
import net.minecraft.world.item.SwordItem;
import net.minecraft.world.item.Tier;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;

/** Bron z bossa: model 3D, opis i efekt specjalny zalezny od rodzaju. */
public class SnowWeapon extends SwordItem {
    public enum Kind { SZABLA, MLOT, ROZGA, BERLO, PIERNIK, KIEL, DZIADEK }

    private final Kind kind;
    private final String id;

    public SnowWeapon(String id, Kind kind, Tier tier, int damage, float speed, boolean fireproof) {
        super(tier, props(tier, damage, speed, fireproof));
        this.id = id;
        this.kind = kind;
    }

    private static Properties props(Tier tier, int damage, float speed, boolean fireproof) {
        Properties p = new Properties().rarity(Rarity.EPIC).attributes(SwordItem.createAttributes(tier, damage, speed));
        return fireproof ? p.fireResistant() : p;
    }

    @Override
    public void appendHoverText(ItemStack stack, TooltipContext ctx, List<Component> lines, TooltipFlag flag) {
        lines.add(Component.translatable("item.snowsmp." + id + ".lore0").withStyle(ChatFormatting.AQUA));
        lines.add(Component.translatable("item.snowsmp." + id + ".lore1").withStyle(ChatFormatting.GRAY, ChatFormatting.ITALIC));
        lines.add(Component.translatable("item.snowsmp." + id + ".boss").withStyle(ChatFormatting.GOLD));
    }

    /** Gracz moze zranic gracza tylko gdy PvP jest dozwolone (arena / event). */
    private static boolean mayHit(LivingEntity attacker, LivingEntity victim) {
        if (attacker instanceof Player a && victim instanceof Player v) {
            return a.canHarmPlayer(v) && pl.snowsmp.SnowSmp.PVP != null && pl.snowsmp.SnowSmp.PVP.allowed(a, v);
        }
        return true;
    }

    @Override
    public boolean hurtEnemy(ItemStack stack, LivingEntity target, LivingEntity attacker) {
        boolean r = super.hurtEnemy(stack, target, attacker);
        if (!(target.level() instanceof ServerLevel level)) {
            return r;
        }
        switch (kind) {
            case SZABLA -> {
                target.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, 60, 1), attacker);
                level.sendParticles(ParticleTypes.SNOWFLAKE, target.getX(), target.getY(1.0), target.getZ(), 12, 0.3, 0.4, 0.3, 0.02);
            }
            case MLOT -> {
                Vec3 push = target.position().subtract(attacker.position()).multiply(1, 0, 1).normalize();
                target.push(push.x * 1.2, 0.45, push.z * 1.2);
                target.hurtMarked = true;
                for (LivingEntity e : level.getEntitiesOfClass(LivingEntity.class, target.getBoundingBox().inflate(3.0),
                        e -> e != attacker && e != target && e.isAlive() && mayHit(attacker, e))) {
                    e.hurt(attacker.damageSources().mobAttack(attacker), 4.0f);
                    Vec3 d = e.position().subtract(target.position()).multiply(1, 0, 1).normalize();
                    e.push(d.x * 0.8, 0.3, d.z * 0.8);
                    e.hurtMarked = true;
                }
                level.sendParticles(ParticleTypes.EXPLOSION, target.getX(), target.getY(), target.getZ(), 1, 0, 0, 0, 0);
                level.playSound(null, target.blockPosition(), SoundEvents.MACE_SMASH_GROUND, SoundSource.PLAYERS, 1.0f, 0.8f);
            }
            case ROZGA -> {
                target.igniteForSeconds(4);
                target.addEffect(new MobEffectInstance(MobEffects.WITHER, 60, 1), attacker);
                level.sendParticles(ParticleTypes.SOUL_FIRE_FLAME, target.getX(), target.getY(0.6), target.getZ(), 10, 0.3, 0.4, 0.3, 0.02);
            }
            case PIERNIK -> {
                attacker.heal(2.0f);
                level.sendParticles(ParticleTypes.HEART, attacker.getX(), attacker.getY(1.1), attacker.getZ(), 2, 0.3, 0.2, 0.3, 0.0);
            }
            case KIEL -> {
                if (attacker.isInWaterOrRain()) {
                    level.sendParticles(ParticleTypes.BUBBLE_COLUMN_UP, target.getX(), target.getY(0.5), target.getZ(), 16, 0.3, 0.5, 0.3, 0.1);
                }
            }
            case BERLO -> target.setTicksFrozen(Math.max(target.getTicksFrozen(), target.getTicksRequiredToFreeze() + 40));
            case DZIADEK -> { }
        }
        return r;
    }

    @Override
    public float getAttackDamageBonus(Entity target, float damage, DamageSource source) {
        if (kind == Kind.KIEL && source.getEntity() instanceof LivingEntity a && a.isInWaterOrRain()) {
            return 5.0f;
        }
        if (kind == Kind.DZIADEK && target.level() instanceof ServerLevel level && level.random.nextFloat() < 0.25f) {
            level.playSound(null, target.blockPosition(), SoundEvents.ZOMBIE_BREAK_WOODEN_DOOR, SoundSource.PLAYERS, 0.8f, 1.6f);
            level.sendParticles(ParticleTypes.CRIT, target.getX(), target.getY(0.7), target.getZ(), 20, 0.3, 0.4, 0.3, 0.3);
            return damage;
        }
        return 0.0f;
    }

    @Override
    public void inventoryTick(ItemStack stack, Level level, Entity entity, int slot, boolean selected) {
        if (kind == Kind.KIEL && selected && !level.isClientSide && level.getGameTime() % 40 == 0
                && entity instanceof LivingEntity le && le.isInWaterOrRain()) {
            le.addEffect(new MobEffectInstance(MobEffects.CONDUIT_POWER, 100, 0, true, false, true));
        }
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        ItemStack stack = player.getItemInHand(hand);
        if (kind != Kind.BERLO) {
            return super.use(level, player, hand);
        }
        if (!level.isClientSide) {
            IceShard shard = new IceShard(level, player);
            shard.shootFromRotation(player, player.getXRot(), player.getYRot(), 0.0f, 2.2f, 0.5f);
            level.addFreshEntity(shard);
            stack.hurtAndBreak(1, player, LivingEntity.getSlotForHand(hand));
        }
        level.playSound(null, player.blockPosition(), SoundEvents.AMETHYST_BLOCK_CHIME, SoundSource.PLAYERS, 1.0f, 1.4f);
        player.getCooldowns().addCooldown(this, 20);
        return InteractionResultHolder.sidedSuccess(stack, level.isClientSide);
    }
}
