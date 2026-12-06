package pl.snowsmp.boss;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import java.util.function.Supplier;
import net.minecraft.core.Holder;
import net.minecraft.core.particles.ParticleOptions;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.world.BossEvent;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.goal.FloatGoal;
import net.minecraft.world.entity.ai.goal.LookAtPlayerGoal;
import net.minecraft.world.entity.ai.goal.MeleeAttackGoal;
import net.minecraft.world.entity.ai.goal.RandomLookAroundGoal;
import net.minecraft.world.entity.ai.goal.WaterAvoidingRandomStrollGoal;
import net.minecraft.world.entity.ai.goal.target.HurtByTargetGoal;
import net.minecraft.world.entity.ai.goal.target.NearestAttackableTargetGoal;
import net.minecraft.world.entity.monster.Monster;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import software.bernie.geckolib.animatable.GeoEntity;
import software.bernie.geckolib.animatable.instance.AnimatableInstanceCache;
import software.bernie.geckolib.animation.AnimatableManager;
import software.bernie.geckolib.animation.AnimationController;
import software.bernie.geckolib.animation.RawAnimation;
import software.bernie.geckolib.util.GeckoLibUtil;

/** Wspolna baza bossow: pasek, druga faza, umiejetnosci z animacjami GeckoLib. */
public abstract class SnowBoss extends Monster implements GeoEntity {
    /** anim = nazwa animacji bez prefiksu, trigger = tick efektu, range = maks. dystans do celu. */
    protected record Ability(String anim, int cooldown, int duration, int trigger, double range, Consumer<LivingEntity> effect) {}

    private static final EntityDataAccessor<String> ACTION = SynchedEntityData.defineId(SnowBoss.class, EntityDataSerializers.STRING);
    private final AnimatableInstanceCache cache = GeckoLibUtil.createInstanceCache(this);
    private final Map<String, RawAnimation> anims = new HashMap<>();
    private final String model;
    private final BossEvent.BossBarColor color;
    private final ServerBossEvent bar;
    private final List<Ability> abilities = new ArrayList<>();
    private final int[] cooldowns;
    private Ability current;
    private int currentTicks;

    protected SnowBoss(EntityType<? extends Monster> type, Level level, String model, String title, BossEvent.BossBarColor color) {
        super(type, level);
        this.model = model;
        this.color = color;
        this.bar = new ServerBossEvent(Component.literal(title), color, BossEvent.BossBarOverlay.NOTCHED_10);
        abilities(abilities);
        cooldowns = new int[abilities.size()];
        for (int i = 0; i < cooldowns.length; i++) {
            cooldowns[i] = 40 + 30 * i;
        }
        this.xpReward = 300;
        setPersistenceRequired();
    }

    protected abstract void abilities(List<Ability> list);

    protected boolean hasWalk() {
        return true;
    }

    protected String walkAnim() {
        return "walk";
    }

    protected boolean canUse(Ability ability) {
        return true;
    }

    protected static AttributeSupplier.Builder base(double health, double speed, double damage, double armor) {
        return Monster.createMonsterAttributes()
                .add(Attributes.MAX_HEALTH, health)
                .add(Attributes.MOVEMENT_SPEED, speed)
                .add(Attributes.ATTACK_DAMAGE, damage)
                .add(Attributes.ARMOR, armor)
                .add(Attributes.FOLLOW_RANGE, 40.0)
                .add(Attributes.KNOCKBACK_RESISTANCE, 0.9);
    }

    public boolean phaseTwo() {
        return getHealth() < getMaxHealth() * 0.5f;
    }

    protected boolean inAction(String anim) {
        return current != null && current.anim().equals(anim);
    }

    @Override
    protected void defineSynchedData(SynchedEntityData.Builder builder) {
        super.defineSynchedData(builder);
        builder.define(ACTION, "");
    }

    @Override
    protected void registerGoals() {
        goalSelector.addGoal(1, new FloatGoal(this));
        goalSelector.addGoal(3, new MeleeAttackGoal(this, 1.0, true));
        goalSelector.addGoal(7, new WaterAvoidingRandomStrollGoal(this, 0.7));
        goalSelector.addGoal(8, new LookAtPlayerGoal(this, Player.class, 16.0f));
        goalSelector.addGoal(9, new RandomLookAroundGoal(this));
        targetSelector.addGoal(1, new HurtByTargetGoal(this));
        targetSelector.addGoal(2, new NearestAttackableTargetGoal<>(this, Player.class, true));
    }

    @Override
    protected void customServerAiStep() {
        super.customServerAiStep();
        bar.setProgress(getHealth() / getMaxHealth());
        bar.setColor(phaseTwo() ? BossEvent.BossBarColor.RED : color);
        for (int i = 0; i < cooldowns.length; i++) {
            cooldowns[i] -= phaseTwo() ? 2 : 1;
        }
        LivingEntity target = getTarget();
        if (current != null) {
            getNavigation().stop();
            currentTicks++;
            if (currentTicks == current.trigger() && target != null && target.isAlive()) {
                current.effect().accept(target);
            }
            if (currentTicks >= current.duration()) {
                current = null;
                entityData.set(ACTION, "");
            }
            return;
        }
        if (target == null || !target.isAlive()) {
            return;
        }
        for (int i = 0; i < abilities.size(); i++) {
            Ability a = abilities.get(i);
            if (cooldowns[i] <= 0 && canUse(a) && distanceTo(target) <= a.range() && hasLineOfSight(target)) {
                current = a;
                currentTicks = 0;
                cooldowns[i] = a.cooldown();
                entityData.set(ACTION, a.anim());
                lookAt(target, 60f, 60f);
                break;
            }
        }
    }
    // ---- pomocnicze efekty ----
    protected List<Player> playersNear(double radius) {
        return level().getEntitiesOfClass(Player.class, getBoundingBox().inflate(radius),
                p -> p.isAlive() && !p.isSpectator() && !p.isCreative());
    }

    protected void particles(ParticleOptions type, int count, double spread) {
        if (level() instanceof ServerLevel server) {
            server.sendParticles(type, getX(), getY() + 0.5, getZ(), count, spread, 0.4, spread, 0.05);
        }
    }

    protected void slam(double radius, float damage, double knock) {
        particles(ParticleTypes.EXPLOSION, 6, radius / 2);
        particles(ParticleTypes.SNOWFLAKE, 60, radius / 2);
        for (Player p : playersNear(radius)) {
            p.hurt(damageSources().mobAttack(this), damage);
            double dx = p.getX() - getX(), dz = p.getZ() - getZ();
            double len = Math.max(0.01, Math.sqrt(dx * dx + dz * dz));
            p.push(dx / len * knock, 0.45, dz / len * knock);
            p.hurtMarked = true;
        }
    }

    protected void volley(LivingEntity target, int count, float damage, double spread) {
        for (int i = 0; i < count; i++) {
            double angle = (i - (count - 1) / 2.0) * spread;
            BossSnowball ball = new BossSnowball(level(), this, damage);
            double dx = target.getX() - getX(), dz = target.getZ() - getZ();
            double rx = dx * Math.cos(angle) - dz * Math.sin(angle);
            double rz = dx * Math.sin(angle) + dz * Math.cos(angle);
            double dy = target.getY(0.33) - ball.getY();
            ball.shoot(rx, dy + Math.sqrt(rx * rx + rz * rz) * 0.18, rz, 1.7f, 2.0f);
            level().addFreshEntity(ball);
        }
    }

    protected void pull(LivingEntity target, double strength) {
        double dx = getX() - target.getX(), dz = getZ() - target.getZ();
        double len = Math.max(0.01, Math.sqrt(dx * dx + dz * dz));
        target.setDeltaMovement(dx / len * strength, 0.35, dz / len * strength);
        target.hurtMarked = true;
    }

    protected void effectNear(double radius, Holder<MobEffect> effect, int ticks, int amplifier) {
        for (Player p : playersNear(radius)) {
            p.addEffect(new MobEffectInstance(effect, ticks, amplifier));
        }
    }

    protected void summon(Supplier<? extends Mob> factory, int count, Consumer<Mob> setup) {
        if (!(level() instanceof ServerLevel server)) {
            return;
        }
        for (int i = 0; i < count; i++) {
            Mob mob = factory.get();
            if (mob == null) {
                continue;
            }
            mob.moveTo(getX() + getRandom().nextInt(7) - 3, getY(), getZ() + getRandom().nextInt(7) - 3,
                    getRandom().nextFloat() * 360f, 0f);
            setup.accept(mob);
            if (getTarget() != null) {
                mob.setTarget(getTarget());
            }
            server.addFreshEntity(mob);
        }
    }

    protected void sound(SoundEvent sound, float pitch) {
        playSound(sound, 3.0f, pitch);
    }

    // ---- smierc, loot, pasek ----
    @Override
    protected void tickDeath() {
        ++deathTime;
        if (deathTime >= 40 && !level().isClientSide() && !isRemoved()) {
            level().broadcastEntityEvent(this, (byte) 60);
            remove(RemovalReason.KILLED);
        }
    }

    @Override
    protected void dropCustomDeathLoot(ServerLevel level, DamageSource source, boolean recentlyHit) {
        super.dropCustomDeathLoot(level, source, recentlyHit);
        Loot.drop(this, level);
        spawnAtLocation(new ItemStack(Items.DIAMOND, 4 + getRandom().nextInt(4)));
        spawnAtLocation(new ItemStack(Items.EMERALD, 8));
        spawnAtLocation(new ItemStack(Items.GOLD_INGOT, 8));
        spawnAtLocation(new ItemStack(Items.EXPERIENCE_BOTTLE, 16));
    }

    @Override
    public boolean removeWhenFarAway(double distance) {
        return false;
    }

    @Override
    public void startSeenByPlayer(ServerPlayer player) {
        super.startSeenByPlayer(player);
        bar.addPlayer(player);
    }

    @Override
    public void stopSeenByPlayer(ServerPlayer player) {
        super.stopSeenByPlayer(player);
        bar.removePlayer(player);
    }

    @Override
    public void readAdditionalSaveData(CompoundTag tag) {
        super.readAdditionalSaveData(tag);
        if (hasCustomName()) {
            bar.setName(getDisplayName());
        }
    }

    // ---- animacje ----
    private RawAnimation anim(String name, boolean loop, boolean hold) {
        return anims.computeIfAbsent(name, n -> {
            String full = "animation." + model + "." + n;
            RawAnimation raw = RawAnimation.begin();
            return loop ? raw.thenLoop(full) : hold ? raw.thenPlayAndHold(full) : raw.thenPlay(full);
        });
    }

    @Override
    public void registerControllers(AnimatableManager.ControllerRegistrar controllers) {
        controllers.add(new AnimationController<>(this, "main", 4, state -> {
            if (isDeadOrDying()) {
                return state.setAndContinue(anim("death", false, true));
            }
            String action = entityData.get(ACTION);
            if (!action.isEmpty()) {
                return state.setAndContinue(anim(action, false, false));
            }
            return state.setAndContinue(state.isMoving() && hasWalk() ? anim(walkAnim(), true, false) : anim("idle", true, false));
        }));
    }

    @Override
    public AnimatableInstanceCache getAnimatableInstanceCache() {
        return cache;
    }
}