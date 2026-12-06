package pl.snowsmp.boss;

import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.world.BossEvent;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.goal.FloatGoal;
import net.minecraft.world.entity.ai.goal.LookAtPlayerGoal;
import net.minecraft.world.entity.ai.goal.RandomLookAroundGoal;
import net.minecraft.world.entity.ai.goal.RangedAttackGoal;
import net.minecraft.world.entity.ai.goal.WaterAvoidingRandomStrollGoal;
import net.minecraft.world.entity.ai.goal.target.HurtByTargetGoal;
import net.minecraft.world.entity.ai.goal.target.NearestAttackableTargetGoal;
import net.minecraft.world.entity.monster.Monster;
import net.minecraft.world.entity.monster.RangedAttackMob;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import pl.snowsmp.SnowSmp;
import software.bernie.geckolib.animatable.GeoEntity;
import software.bernie.geckolib.animatable.instance.AnimatableInstanceCache;
import software.bernie.geckolib.animation.AnimatableManager;
import software.bernie.geckolib.animation.AnimationController;
import software.bernie.geckolib.animation.PlayState;
import software.bernie.geckolib.animation.RawAnimation;
import software.bernie.geckolib.util.GeckoLibUtil;

/** Zbuntowany Balwan: boss z obszarowym rzutem sniezkami, przyzywaniem malych balwanow i druga faza. */
public class RebelSnowman extends Monster implements GeoEntity, RangedAttackMob {
    private static final String A = "animation.zbuntowany_balwan.";
    private static final RawAnimation IDLE = RawAnimation.begin().thenLoop(A + "idle");
    private static final RawAnimation WALK = RawAnimation.begin().thenLoop(A + "walk");
    private static final RawAnimation THROW = RawAnimation.begin().thenPlay(A + "attack_throw");
    private static final RawAnimation SUMMON = RawAnimation.begin().thenPlay(A + "summon");
    private static final RawAnimation DEATH = RawAnimation.begin().thenPlayAndHold(A + "death");
    private static final EntityDataAccessor<Integer> ACTION = SynchedEntityData.defineId(RebelSnowman.class, EntityDataSerializers.INT);
    private static final int NONE = 0, THROWING = 1, SUMMONING = 2;

    private final AnimatableInstanceCache cache = GeckoLibUtil.createInstanceCache(this);
    private final ServerBossEvent bossBar = new ServerBossEvent(Component.literal("Zbuntowany Bałwan"),
            BossEvent.BossBarColor.WHITE, BossEvent.BossBarOverlay.NOTCHED_10);
    private int actionTicks;
    private int summonCooldown = 200;
    private int slamCooldown;

    public RebelSnowman(EntityType<? extends Monster> type, Level level) {
        super(type, level);
        this.xpReward = 250;
        setPersistenceRequired();
    }

    public static AttributeSupplier.Builder createAttributes() {
        return Monster.createMonsterAttributes()
                .add(Attributes.MAX_HEALTH, 300.0)
                .add(Attributes.MOVEMENT_SPEED, 0.24)
                .add(Attributes.ATTACK_DAMAGE, 9.0)
                .add(Attributes.FOLLOW_RANGE, 40.0)
                .add(Attributes.KNOCKBACK_RESISTANCE, 0.8)
                .add(Attributes.ARMOR, 6.0);
    }

    @Override
    protected void defineSynchedData(SynchedEntityData.Builder builder) {
        super.defineSynchedData(builder);
        builder.define(ACTION, NONE);
    }

    @Override
    protected void registerGoals() {
        goalSelector.addGoal(1, new FloatGoal(this));
        goalSelector.addGoal(2, new RangedAttackGoal(this, 1.0, 30, 20.0f));
        goalSelector.addGoal(5, new WaterAvoidingRandomStrollGoal(this, 0.8));
        goalSelector.addGoal(6, new LookAtPlayerGoal(this, Player.class, 16.0f));
        goalSelector.addGoal(7, new RandomLookAroundGoal(this));
        targetSelector.addGoal(1, new HurtByTargetGoal(this));
        targetSelector.addGoal(2, new NearestAttackableTargetGoal<>(this, Player.class, true));
    }

    private boolean phaseTwo() {
        return getHealth() < getMaxHealth() * 0.5f;
    }

    private void setAction(int action, int ticks) {
        entityData.set(ACTION, action);
        actionTicks = ticks;
    }

    @Override
    public void performRangedAttack(LivingEntity target, float velocity) {
        int spread = phaseTwo() ? 2 : 1;
        for (int i = -spread; i <= spread; i++) {
            BossSnowball ball = new BossSnowball(level(), this, 5.0f);
            double dx = target.getX() - getX();
            double dz = target.getZ() - getZ();
            double angle = i * 0.14;
            double rx = dx * Math.cos(angle) - dz * Math.sin(angle);
            double rz = dx * Math.sin(angle) + dz * Math.cos(angle);
            double dy = target.getY(0.33) - ball.getY();
            ball.shoot(rx, dy + Math.sqrt(rx * rx + rz * rz) * 0.18, rz, 1.7f, 2.0f);
            level().addFreshEntity(ball);
        }
        playSound(SoundEvents.SNOW_GOLEM_SHOOT, 2.0f, 0.6f);
        setAction(THROWING, 14);
    }

    @Override
    protected void customServerAiStep() {
        super.customServerAiStep();
        bossBar.setProgress(getHealth() / getMaxHealth());
        bossBar.setColor(phaseTwo() ? BossEvent.BossBarColor.RED : BossEvent.BossBarColor.WHITE);
        if (actionTicks > 0 && --actionTicks == 0) {
            entityData.set(ACTION, NONE);
        }
        LivingEntity target = getTarget();
        if (target == null) {
            return;
        }
        if (--summonCooldown <= 0 && level() instanceof ServerLevel server) {
            summonCooldown = phaseTwo() ? 240 : 400;
            setAction(SUMMONING, 30);
            playSound(SoundEvents.EVOKER_PREPARE_SUMMON, 2.0f, 1.2f);
            int count = phaseTwo() ? 4 : 2;
            for (int k = 0; k < count; k++) {
                MiniSnowman mini = SnowSmp.MINI_SNOWMAN.get().create(server);
                if (mini != null) {
                    mini.moveTo(getX() + getRandom().nextInt(7) - 3, getY(), getZ() + getRandom().nextInt(7) - 3,
                            getRandom().nextFloat() * 360f, 0f);
                    mini.setTarget(target);
                    server.addFreshEntity(mini);
                }
            }
        }
        if (slamCooldown > 0) {
            slamCooldown--;
        } else if (distanceToSqr(target) < 9.0) {
            doHurtTarget(target);
            double dx = target.getX() - getX(), dz = target.getZ() - getZ();
            double len = Math.max(0.01, Math.sqrt(dx * dx + dz * dz));
            target.push(dx / len * 1.4, 0.5, dz / len * 1.4);
            target.hurtMarked = true;
            slamCooldown = 40;
        }
    }

    @Override
    public boolean hurt(DamageSource source, float amount) {
        if (source.is(DamageTypeTags.IS_FIRE)) {
            amount *= 2.0f;
        }
        return super.hurt(source, amount);
    }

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
        spawnAtLocation(new ItemStack(Items.DIAMOND, 3 + getRandom().nextInt(3)));
        spawnAtLocation(new ItemStack(Items.GOLD_INGOT, 6));
        spawnAtLocation(new ItemStack(Items.SNOW_BLOCK, 32));
        spawnAtLocation(new ItemStack(Items.CARROT, 1));
    }

    @Override
    public boolean removeWhenFarAway(double distance) {
        return false;
    }

    @Override
    public void startSeenByPlayer(ServerPlayer player) {
        super.startSeenByPlayer(player);
        bossBar.addPlayer(player);
    }

    @Override
    public void stopSeenByPlayer(ServerPlayer player) {
        super.stopSeenByPlayer(player);
        bossBar.removePlayer(player);
    }

    @Override
    public void readAdditionalSaveData(CompoundTag tag) {
        super.readAdditionalSaveData(tag);
        if (hasCustomName()) {
            bossBar.setName(getDisplayName());
        }
    }

    @Override
    public void registerControllers(AnimatableManager.ControllerRegistrar controllers) {
        controllers.add(new AnimationController<>(this, "main", 4, state -> {
            if (isDeadOrDying()) {
                return state.setAndContinue(DEATH);
            }
            int action = entityData.get(ACTION);
            if (action == THROWING) {
                return state.setAndContinue(THROW);
            }
            if (action == SUMMONING) {
                return state.setAndContinue(SUMMON);
            }
            return state.setAndContinue(state.isMoving() ? WALK : IDLE);
        }));
    }

    @Override
    public AnimatableInstanceCache getAnimatableInstanceCache() {
        return cache;
    }
}