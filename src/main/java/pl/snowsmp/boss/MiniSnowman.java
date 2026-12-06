package pl.snowsmp.boss;

import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.ai.goal.LookAtPlayerGoal;
import net.minecraft.world.entity.ai.goal.RandomLookAroundGoal;
import net.minecraft.world.entity.ai.goal.RangedAttackGoal;
import net.minecraft.world.entity.ai.goal.WaterAvoidingRandomStrollGoal;
import net.minecraft.world.entity.ai.goal.target.NearestAttackableTargetGoal;
import net.minecraft.world.entity.animal.SnowGolem;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;

/** Maly balwan: wrogi pomocnik bossa, rzuca sniezkami w graczy. */
public class MiniSnowman extends SnowGolem implements software.bernie.geckolib.animatable.GeoEntity {
    private final software.bernie.geckolib.animatable.instance.AnimatableInstanceCache cache =
            software.bernie.geckolib.util.GeckoLibUtil.createInstanceCache(this);
    private static final String A = "animation.maly_balwan.";
    private static final software.bernie.geckolib.animation.RawAnimation IDLE = software.bernie.geckolib.animation.RawAnimation.begin().thenLoop(A + "idle");
    private static final software.bernie.geckolib.animation.RawAnimation WALK = software.bernie.geckolib.animation.RawAnimation.begin().thenLoop(A + "walk");
    private static final software.bernie.geckolib.animation.RawAnimation ATTACK = software.bernie.geckolib.animation.RawAnimation.begin().thenPlay(A + "attack");
    private static final software.bernie.geckolib.animation.RawAnimation DEATH = software.bernie.geckolib.animation.RawAnimation.begin().thenPlayAndHold(A + "death");

    @Override
    public void registerControllers(software.bernie.geckolib.animation.AnimatableManager.ControllerRegistrar controllers) {
        controllers.add(new software.bernie.geckolib.animation.AnimationController<>(this, "main", 3, state -> {
            if (isDeadOrDying()) {
                return state.setAndContinue(DEATH);
            }
            if (swinging) {
                return state.setAndContinue(ATTACK);
            }
            return state.setAndContinue(state.isMoving() ? WALK : IDLE);
        }));
    }

    @Override
    public software.bernie.geckolib.animatable.instance.AnimatableInstanceCache getAnimatableInstanceCache() {
        return cache;
    }

    public MiniSnowman(EntityType<? extends SnowGolem> type, Level level) {
        super(type, level);
        setPumpkin(false);
    }

    @Override
    protected void registerGoals() {
        goalSelector.addGoal(1, new RangedAttackGoal(this, 1.2, 25, 12.0f));
        goalSelector.addGoal(2, new WaterAvoidingRandomStrollGoal(this, 1.0, 1.0E-7f));
        goalSelector.addGoal(3, new LookAtPlayerGoal(this, Player.class, 8.0f));
        goalSelector.addGoal(4, new RandomLookAroundGoal(this));
        targetSelector.addGoal(1, new NearestAttackableTargetGoal<>(this, Player.class, true));
    }

    @Override
    public void performRangedAttack(LivingEntity target, float velocity) {
        BossSnowball ball = new BossSnowball(level(), this, 2.0f);
        double dx = target.getX() - getX();
        double dy = target.getEyeY() - 1.1 - ball.getY();
        double dz = target.getZ() - getZ();
        ball.shoot(dx, dy + Math.sqrt(dx * dx + dz * dz) * 0.2, dz, 1.6f, 8.0f);
        playSound(SoundEvents.SNOW_GOLEM_SHOOT, 1.0f, 0.4f / (getRandom().nextFloat() * 0.4f + 0.8f));
        level().addFreshEntity(ball);
        swing(net.minecraft.world.InteractionHand.MAIN_HAND);
    }
}