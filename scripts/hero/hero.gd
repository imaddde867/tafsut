class_name Hero
extends Combatant
## Hero controller: camera-relative movement, jump, 3-hit melee combo, guard and perfect guard,
## dodge roll with i-frames, lock-on and the Fatal Attack.
## Tuning values are @export so they can be tweaked live in the Inspector.
## Movement and combat values were approved by Imad on 2026-12-18 ("perfect").
##
## How it is organized:
##   - One explicit `state` (FREE, GUARD, ATTACK, DODGE, STUN, FATAL, DEAD). Every transition
##     goes through _set_state(), so leaving a state always cleans it up.
##   - Input callbacks only record what the player wants (_want_attack, ...). Everything acts
##     on the physics tick, so timing is identical at any frame rate.
##   - Attack timing (windup / active / recovery) is data and timers; tweens only show it.
##     Real animations can replace the tweens without touching the combat rules.
##
## Scene layout:
##   Hero (CharacterBody3D)
##     Pivot (Node3D)      yaw only: where the hero faces. The Hitbox lives here.
##       Visual (Node3D)   purely visual: tilt, roll, death squash (later: model + AnimationPlayer)
##     CameraRig           see scripts/camera/camera_rig.gd

enum State { FREE, GUARD, ATTACK, DODGE, STUN, FATAL, DEAD }
enum Phase { WINDUP, ACTIVE, RECOVERY }

@export_group("Movement")
@export var move_speed := 5.0          ## Run speed, m/s. Classic action-adventure jog.
@export var acceleration := 22.0   ## How fast we reach full speed (m/s per s). Higher = snappier.
@export var deceleration := 30.0   ## How fast we stop when keys are released.
@export var air_control := 0.3     ## Fraction of acceleration available mid-air.
@export var turn_speed := 8.0      ## How fast the body turns to face movement.
@export var kill_height := -20.0   ## Falling below this puts you back at the spawn point.

@export_group("Sprint")
@export var sprint_speed := 7.5        ## m/s. Movement, combat and camera are otherwise untouched.
@export var sprint_drain := 14.0       ## Stamina per second, only while an enemy is after you. Exploring is free.
@export var sprint_min_stamina := 15.0 ## Needed to start a sprint in a fight, so it can't stutter on the last drop.
@export var sprint_clear_range := 4.0  ## This close to an enemy that is after you, you can only sprint AWAY from it.

@export_group("Jump")
@export var jump_height := 1.2         ## Apex height in meters (full press).
@export var time_to_apex := 0.3        ## Seconds to reach the apex. Lower = snappier.
@export var fall_multiplier := 1.8     ## Falling gravity vs rising gravity. >1 removes the "moon" float.
@export var short_hop_multiplier := 3.0 ## Gravity while rising if jump is released early (short hops).
@export var coyote_time := 0.1         ## Grace period to still jump just after walking off a ledge.
@export var jump_buffer := 0.12        ## A jump pressed this long before landing still fires.

@export_group("Combat")
@export var combo_damage: Array[int] = [10, 10, 25]          ## Damage of hit 1, 2, 3.
@export var combo_knockback: Array[float] = [2.5, 2.5, 7.0]  ## Push speed (m/s) of hit 1, 2, 3.
@export var combo_poise: Array[float] = [7.0, 7.0, 14.0]     ## Poise damage of hit 1, 2, 3.
@export var windup := 0.06         ## Seconds of anticipation before the first swing.
@export var chain_windup := 0.03   ## Shorter windup for hits 2 and 3, so the chain flows.
@export var active_time := 0.1     ## Seconds the swing can hit.
@export var recovery := 0.3        ## Follow-through if you stop attacking. A click cancels it instantly.
@export var move_cancel_after := 0.1  ## Moving cancels recovery after this many seconds.
@export var attack_move_factor := 0.7  ## Fraction of run speed you keep while attacking (strafe freely).
@export var lunge_speed := 1.5     ## Small forward step added during each swing's hit window.
@export var hit_stop := 0.06       ## Real seconds the game freezes on impact (x1.6 for the finisher).
@export var shake_strength := 0.07 ## Camera shake on impact, meters (x2 for the finisher).

@export_group("Health")
@export var invuln_time := 0.6     ## Seconds of invulnerability after being hit.
@export var respawn_delay := 2.0
@export var hit_stun := 0.4        ## Getting hit cancels your attack and locks you for this long.

@export_group("Stamina")
@export var max_stamina := 100.0
@export var stamina_regen := 35.0   ## Per second, once the delay has passed.
@export var regen_delay := 0.6      ## Seconds after spending before stamina refills.
@export var attack_cost := 16.0
@export var dodge_cost := 20.0
@export var jump_cost := 8.0

@export_group("Dodge")
@export var dodge_distance := 3.8
@export var dodge_time := 0.42
@export var iframe_start := 0.03    ## Invulnerable from this many seconds into the dodge...
@export var iframe_end := 0.3       ## ...until this many. Dodge too early or late and you get hit.

@export_group("Lock-on")
@export var lock_range := 15.0
@export var lock_break_range := 22.0
@export var lock_center_weight := 6.0  ## How much "near the screen center" beats "close" when picking.
@export var flick_threshold := 260.0  ## Mouse pixels of quick sideways flick to switch target.
@export var flick_cooldown := 0.5     ## Seconds after a switch before another is allowed.
@export var stick_flick := 0.75       ## Right-stick deflection that switches target while locked on.

@export_group("Guard")
@export var guard_move_factor := 0.5      ## Fraction of run speed while guarding.
@export var guard_damage_taken := 0.2     ## Fraction of damage that still gets through a block.
@export var guard_stamina_mult := 1.5     ## Stamina lost per point of blocked damage.
@export var guard_regen_factor := 0.35    ## Stamina regen speed while holding guard.
@export var perfect_window := 0.15        ## Guard pressed this close before impact = perfect guard.
@export var perfect_poise := 35.0         ## Poise damage a perfect guard deals to the attacker.
@export var perfect_stamina := 5.0        ## Small stamina reward for a perfect guard.
@export var guard_break_time := 0.8       ## Helpless seconds when stamina runs out while blocking.
@export var guard_break_damage := 0.6     ## Fraction of the hit that comes through a broken guard.

@export_group("Fatal attack")
@export var fatal_damage := 60
@export var fatal_range := 3.0

signal popup(text: String)
signal died
signal respawned

const WEAPON_REST := Vector3(-50, 0, 0)
const WEAPON_GUARD := Vector3(20, 75, 0)  ## Blade held across the front.
const WEAPON_BROKEN := Vector3(-80, -30, 0)
## Start and end pose (degrees) of each swing: right-to-left, left-to-right, overhead.
const SWING_POSES: Array[Array] = [
	[Vector3(0, 85, 0), Vector3(0, -80, 0)],
	[Vector3(0, -85, 0), Vector3(0, 80, 0)],
	[Vector3(95, 0, 0), Vector3(-55, 0, 0)],
]
const CHEST := Vector3(0, 1.3, 0)
const SIMPLE_GRAVITY := 25.0  ## Gravity while dead or rolling (no jump shaping needed).
## Fatal Attack timeline (game seconds): step in, raise, strike, then hold through the freeze.
const FATAL_STEP_TIME := 0.12
const FATAL_STRIKE_AT := 0.2
const FATAL_IMPACT_AT := 0.27
const FATAL_FREEZE := 0.25    ## Real seconds of hit-stop on impact.
const FATAL_END_AT := 0.63    ## Impact + the (slowed) freeze + 0.35 s follow-through.

var state := State.FREE
var stamina := 0.0
var spawn_point := Vector3.ZERO  ## Where you respawn. A level or checkpoint can move it.

# Input intents: set by input callbacks, consumed on the next physics tick.
var _want_attack := false
var _want_dodge := false
var _want_lock := false
var _want_sprint_toggle := false
var _want_switch := 0.0

var _clock := 0.0            ## Game-time seconds (slowed by hit-stop), advanced every physics tick.
var _coyote_timer := 0.0
var _buffer_timer := 0.0
var _last_input_dir := Vector3.ZERO
var _invuln := 0.0
var _flash_t := 0.0
var _regen_timer := 0.0
var _hurt_material := StandardMaterial3D.new()

# SPRINT (part of FREE: every other state ends it)
var _sprinting := false
var _sprint_latched := false  ## Gamepad: one click keeps you sprinting until the stick is let go.
var _sprint_winded := false   ## Ran out of stamina: let go of the button before sprinting again.

# ATTACK
var _phase := Phase.WINDUP
var _phase_t := 0.0          ## Seconds left in the current phase (elapsed, for RECOVERY).
var _combo_index := 0
var _queued := false         ## A click arrived during this swing: chain when it ends.
var _hit_this_swing: Array[Combatant] = []
var _swing_tween: Tween
var _weapon_tween: Tween

# DODGE
var _dodge_t := 0.0
var _dodge_dir := Vector3.ZERO
var _dodge_queued := false        ## Dodge pressed during a swing's hit window: roll when it ends.
var _attack_after_dodge := false  ## Attack pressed mid-roll: swing the moment it ends.
var _roll_tween: Tween

# GUARD / STUN
var _guard_started := 0.0    ## _clock when the guard went up, for perfect-guard timing.
var _stun_t := 0.0
var _stun_broken := false    ## This stun is a guard break (weapon knocked aside).

# FATAL
var _fatal_target: Combatant
var _fatal_t := 0.0
var _fatal_stage := 0
var _fatal_dir := Vector3.ZERO
var _fatal_step := Vector3.ZERO  ## Velocity that carries us to striking distance.

# DEAD
var _dead_t := 0.0

# LOCK-ON
var _lock_target: Combatant
var _lock_marker: MeshInstance3D
var _flick := 0.0
var _flick_cooldown := 0.0
var _stick_centered := true

@onready var pivot: Node3D = $Pivot
@onready var visual: Node3D = $Pivot/Visual
@onready var mesh: MeshInstance3D = $Pivot/Visual/Mesh
@onready var weapon_pivot: Node3D = $Pivot/Visual/WeaponPivot
@onready var hitbox: Area3D = $Pivot/Hitbox
@onready var camera_rig: CameraRig = $CameraRig


## Turns the hero and the camera at once, for when time or place has changed out of sight.
func look_toward(yaw: float) -> void:
	pivot.rotation.y = yaw
	camera_rig.jump_to(yaw)


func _ready() -> void:
	super()
	weapon_pivot.rotation_degrees = WEAPON_REST
	spawn_point = global_position
	_hurt_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_hurt_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_hurt_material.albedo_color = Color(1, 0.1, 0.05, 0.7)
	stamina = max_stamina
	_build_lock_marker()


func is_dead() -> bool:
	return state == State.DEAD


func is_dodging() -> bool:
	return state == State.DODGE


func is_in_iframes() -> bool:
	return state == State.DODGE and _dodge_t >= iframe_start and _dodge_t <= iframe_end


func is_sprinting() -> bool:
	return _sprinting


# --- Input: record intent only ------------------------------------------------------------

func _unhandled_input(event: InputEvent) -> void:
	var motion := event as InputEventMouseMotion
	if motion:
		# Locked on, only a FAST sideways flick switches target: the accumulator leaks away
		# quickly (see _process), so slow drift never adds up, and there's a cooldown.
		if _lock_target and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			_flick += motion.screen_relative.x  # real mouse pixels, whatever the window size
			if absf(_flick) > flick_threshold and _flick_cooldown <= 0.0:
				_want_switch = signf(_flick)
				_flick = 0.0
		return
	if event.is_action_pressed("attack"):
		_want_attack = true
	elif event.is_action_pressed("dodge"):
		_want_dodge = true
	elif event.is_action_pressed("lock_on"):
		_want_lock = true
	elif event.is_action_pressed("switch_target_left"):
		_want_switch = -1.0
	elif event.is_action_pressed("switch_target_right"):
		_want_switch = 1.0
	elif event is InputEventJoypadButton and event.is_action_pressed("sprint"):
		_want_sprint_toggle = true  # holding a stick down while steering it is awkward: click instead


func _process(delta: float) -> void:
	_flick = lerpf(_flick, 0.0, 1.0 - exp(-15.0 * delta))
	_flick_cooldown -= delta


# --- Main tick ----------------------------------------------------------------------------

func _physics_process(delta: float) -> void:
	_clock += delta
	_invuln -= delta
	_tick_flash(delta)
	_update_lock()

	# Move input as a 2D vector, turned into a 3D direction relative to the camera's facing.
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var direction := Vector3(input.x, 0.0, input.y).rotated(Vector3.UP, camera_rig.yaw())
	_last_input_dir = direction

	if global_position.y < kill_height and state != State.DEAD:  # safety net: fell out of the world
		global_position = spawn_point
		reset_physics_interpolation()
		velocity = Vector3.ZERO

	_handle_intents()
	_update_stamina(delta)

	match state:
		State.DEAD:
			_tick_dead(delta)
			return
		State.STUN:
			_tick_stun(delta)
			return
		State.FATAL:
			_tick_fatal(delta)
			return

	_update_guard()
	if _dodge_queued and not _in_hit_window():
		_try_dodge()
	if state == State.DODGE:
		_tick_dodge(delta)
		return

	_update_sprint(direction, delta)
	_apply_jump_and_gravity(delta)

	# Accelerate toward the target speed instead of snapping to it.
	var target := direction * (sprint_speed if _sprinting else move_speed)
	if state == State.GUARD:
		target *= guard_move_factor
	elif state == State.ATTACK:
		target *= attack_move_factor
		if _phase == Phase.ACTIVE:
			target += _facing() * lunge_speed
	var rate := acceleration if target != Vector3.ZERO else deceleration
	if not is_on_floor():
		rate *= air_control
	var horizontal := Vector3(velocity.x, 0.0, velocity.z).move_toward(target, rate * delta)
	velocity.x = horizontal.x
	velocity.z = horizontal.z
	move_and_slide()

	# Turn only the visual pivot, so the camera stays independent. Locked on: face the target
	# and strafe around it. Free or sprinting: face where we move. Guarding (not locked): face the camera.
	if state == State.GUARD and not _lock_target:
		pivot.rotation.y = lerp_angle(pivot.rotation.y, camera_rig.yaw(), 1.0 - exp(-turn_speed * 2.0 * delta))
	elif state != State.ATTACK:
		if _lock_target and not _sprinting:
			pivot.rotation.y = lerp_angle(pivot.rotation.y, _yaw_of(_to_target()), 1.0 - exp(-turn_speed * 1.5 * delta))
		elif direction.length() > 0.01:
			pivot.rotation.y = lerp_angle(pivot.rotation.y, _yaw_of(direction), 1.0 - exp(-turn_speed * delta))

	if state == State.ATTACK:
		_tick_attack(delta)


## Turns this tick's input intents into actions, depending on the current state.
func _handle_intents() -> void:
	var want_attack := _want_attack
	var want_dodge := _want_dodge
	var want_lock := _want_lock
	var want_switch := _want_switch
	if _want_sprint_toggle:
		_sprint_latched = not _sprint_latched
	_want_sprint_toggle = false
	_want_attack = false
	_want_dodge = false
	_want_lock = false
	_want_switch = 0.0

	_update_stick_switch()
	if state == State.DEAD:
		return
	if want_lock:
		_set_lock(null if _lock_target else _find_lock_target())
	if want_switch != 0.0 and _lock_target:
		_switch_target(want_switch)
	if state == State.STUN:
		return  # stunned or guard broken: no actions until you recover
	if want_attack:
		_on_attack_pressed()
	if want_dodge:
		_try_dodge()


func _on_attack_pressed() -> void:
	if state == State.FATAL:
		return
	if state == State.GUARD:
		_set_state(State.FREE)  # attacking drops the guard
	var groggy := _find_fatal_target()
	if groggy and state != State.DODGE and not _in_hit_window():
		_start_fatal(groggy)
	elif state == State.DODGE:
		_attack_after_dodge = true  # buffered: swing the moment the roll ends
	elif state == State.ATTACK:
		_queued = true  # buffered: the next combo hit fires when this swing ends
	elif stamina > 0.0:
		_start_combo()


## Single place for state changes: whatever we leave gets cleaned up here.
func _set_state(new_state: State) -> void:
	var old := state
	if old == new_state:
		return
	state = new_state
	_sprinting = false
	if new_state in [State.STUN, State.FATAL, State.DEAD]:
		_dodge_queued = false  # a roll asked for before this must not happen by itself after it
	match old:
		State.ATTACK:
			_queued = false
			_combo_index = 0
			if _swing_tween:
				_swing_tween.kill()
			if new_state != State.GUARD:
				_pose_weapon(WEAPON_REST, 0.12)
		State.GUARD:
			if new_state != State.ATTACK:
				_pose_weapon(WEAPON_REST, 0.12)
		State.DODGE:
			_dodge_queued = false
			_attack_after_dodge = false
			if _roll_tween:
				_roll_tween.kill()
			visual.rotation.x = 0.0
		State.STUN:
			visual.rotation.z = 0.0
			if _stun_broken and new_state == State.FREE:
				_pose_weapon(WEAPON_REST, 0.15)
			_stun_broken = false
		State.FATAL:
			_fatal_target = null
			if new_state != State.FREE:
				_pose_weapon(WEAPON_REST, 0.12)


# --- Sprint -------------------------------------------------------------------------------

## Keyboard: hold. Gamepad: click the left stick once; letting the stick go (or clicking again)
## stops. Attacking, guarding or being hit ends it; a roll does not. A jump keeps the speed.
## Close to an enemy it only works for getting away: sprinting circles around the Brute dodged most
## of its swings, and stepping aside must never be a safe answer. Up close, footwork is unchanged.
func _update_sprint(direction: Vector3, delta: float) -> void:
	var held := Input.is_action_pressed("sprint")
	var steering := direction.length() >= 0.5
	if not held:
		_sprint_winded = false
	if (not steering and not held) or state != State.FREE:
		_sprint_latched = false
	var hunted := false
	var circling := false
	for node in get_tree().get_nodes_in_group("enemy"):
		var e := node as Combatant
		if e == null or not e.is_hunting():
			continue
		hunted = true
		var away := global_position - e.global_position
		away.y = 0.0
		if away.length() < sprint_clear_range and direction.dot(away.normalized()) < 0.5 * direction.length():
			circling = true
	var able := is_on_floor() and (not hunted or stamina >= sprint_min_stamina)
	_sprinting = state == State.FREE and steering and (held or _sprint_latched) and not _sprint_winded \
		and not circling and (_sprinting or able)
	if _sprinting and hunted:
		stamina = maxf(stamina - sprint_drain * delta, 0.0)
		_regen_timer = regen_delay
		if stamina <= 0.0:
			_sprinting = false
			_sprint_latched = false
			_sprint_winded = held


## Jump physics are derived from height and time, which are easier to reason about than raw
## gravity numbers: gravity = 2h / t^2, launch speed = 2h / t.
func _apply_jump_and_gravity(delta: float, allow_jump := true) -> void:
	var rise_gravity := 2.0 * jump_height / (time_to_apex * time_to_apex)
	var jump_speed := 2.0 * jump_height / time_to_apex

	if is_on_floor():
		_coyote_timer = coyote_time
	else:
		_coyote_timer -= delta
	_buffer_timer -= delta
	if Input.is_action_just_pressed("jump"):
		_buffer_timer = jump_buffer

	if allow_jump and _buffer_timer > 0.0 and _coyote_timer > 0.0 and _spend(jump_cost):
		if state == State.ATTACK:
			_set_state(State.FREE)  # jumping cancels the swing: movement always wins
		velocity.y = jump_speed
		_buffer_timer = 0.0
		_coyote_timer = 0.0
		return

	if is_on_floor():
		return
	var g := rise_gravity
	if velocity.y < 0.0:
		g *= fall_multiplier
	elif not Input.is_action_pressed("jump"):
		g *= short_hop_multiplier
	velocity.y -= g * delta


# --- Combo --------------------------------------------------------------------------------
## Combo flow: a click during a swing is buffered and fires the instant that swing's hit
## window ends (no waiting for the follow-through). A click during the follow-through
## cancels it immediately. Only if you stop clicking do you play out the recovery.
## After the finisher the chain loops back to hit 1.

func _start_combo() -> void:
	_set_state(State.ATTACK)
	_combo_index = 0
	if not _spend(attack_cost):
		_end_combo()
		return
	_start_swing(false)


## One swing = windup (anticipation), then active (can hit), then recovery (follow-through).
func _start_swing(chained: bool) -> void:
	_queued = false
	_hit_this_swing.clear()
	# Attacks go at the locked target, else where the camera looks (not where you walk).
	pivot.rotation.y = _yaw_of(_to_target()) if _lock_target else camera_rig.yaw()
	_phase = Phase.WINDUP
	_phase_t = chain_windup if chained else windup
	if _weapon_tween:
		_weapon_tween.kill()  # a leftover guard/rest pose tween must not fight the swing
	if _swing_tween:
		_swing_tween.kill()
	_swing_tween = create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS)
	_swing_tween.tween_property(weapon_pivot, "rotation_degrees", SWING_POSES[_combo_index][0], _phase_t) \
		.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)


func _tick_attack(delta: float) -> void:
	match _phase:
		Phase.WINDUP:
			_phase_t -= delta
			if _phase_t <= 0.0:
				_phase = Phase.ACTIVE
				_phase_t = active_time
				_swing_tween = create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS)
				_swing_tween.tween_property(weapon_pivot, "rotation_degrees", SWING_POSES[_combo_index][1], active_time) \
					.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		Phase.ACTIVE:
			_check_hits()
			_phase_t -= delta
			if _phase_t <= 0.0:
				if _queued:
					_chain()
				else:
					_phase = Phase.RECOVERY
					_phase_t = 0.0
		Phase.RECOVERY:
			_phase_t += delta
			if _queued:
				_chain()
			elif _phase_t >= move_cancel_after and _last_input_dir.length() > 0.01:
				_end_combo()  # moving away cancels the follow-through
			elif _phase_t >= recovery:
				_end_combo()


func _chain() -> void:
	_combo_index = (_combo_index + 1) % SWING_POSES.size()
	if not _spend(attack_cost):
		_end_combo()  # out of stamina: the combo ends
		return
	_start_swing(true)


func _end_combo() -> void:
	state = State.FREE  # direct: keep the slower rest pose below instead of the cancel pose
	_queued = false
	_combo_index = 0
	_pose_weapon(WEAPON_REST, 0.15)


func _in_hit_window() -> bool:
	return state == State.ATTACK and _phase == Phase.ACTIVE


func _check_hits() -> void:
	for body in hitbox.get_overlapping_bodies():
		var target := body as Combatant
		if target == null or target == self or target in _hit_this_swing or is_walled_off_from(target):
			continue
		_hit_this_swing.append(target)
		var push := target.global_position - global_position
		push.y = 0.0
		var i := _combo_index
		target.take_hit(HitData.make(combo_damage[i], push.normalized() * combo_knockback[i], combo_poise[i], self))
		_impact(i == SWING_POSES.size() - 1)


## Hit stop + camera shake: the two cheapest, strongest tools for making hits feel heavy.
func _impact(finisher: bool) -> void:
	camera_rig.shake(shake_strength * (2.0 if finisher else 1.0))
	HitStop.request(hit_stop * (1.6 if finisher else 1.0))


# --- Taking damage ------------------------------------------------------------------------

## Called by enemies. Knockback goes straight into velocity; normal acceleration then
## brakes it, so being hit pushes you without taking control away for long.
## Unblockable (red) attacks: guard and perfect guard do nothing, only dodging works.
func take_hit(hit: HitData) -> void:
	if state == State.DEAD or _invuln > 0.0 or is_in_iframes():
		return
	var damage := hit.damage
	if state == State.GUARD and not hit.unblockable and _is_facing_threat(hit.knockback):
		if _clock - _guard_started <= perfect_window:
			_perfect_guard(hit.attacker)
			return
		var cost := damage * guard_stamina_mult
		if stamina >= cost:
			_blocked(damage, hit.knockback)
			return
		# Not enough stamina: the guard breaks and part of the hit comes through.
		stamina = 0.0
		_guard_break()
		damage = int(damage * guard_break_damage)
	health = maxi(health - damage, 0)
	_invuln = invuln_time
	# Hit stun: a clean hit interrupts whatever you were doing. Trading hits is a losing game.
	_stun(hit_stun, 0.12)
	velocity.x = hit.knockback.x
	velocity.z = hit.knockback.z
	health_changed.emit(health, max_health)
	_impact(false)
	camera_rig.shake(shake_strength * 3.0)
	_hurt_flash()
	if health == 0:
		_die()


## Enters (or extends) STUN. A longer stun already running is kept.
func _stun(time: float, tilt: float) -> void:
	if state == State.STUN and _stun_t >= time:
		return
	_set_state(State.STUN)
	_stun_t = time
	visual.rotation.z = maxf(visual.rotation.z, tilt)


func _tick_stun(delta: float) -> void:
	_stun_t -= delta
	_apply_jump_and_gravity(delta, false)  # gravity only: no jumping out of stun
	var slow := Vector3(velocity.x, 0.0, velocity.z).move_toward(Vector3.ZERO, deceleration * delta)
	velocity.x = slow.x
	velocity.z = slow.z
	move_and_slide()
	if _stun_t <= 0.0:
		_set_state(State.FREE)


func _hurt_flash() -> void:
	mesh.material_overlay = _hurt_material
	_flash_t = 0.12


func _tick_flash(delta: float) -> void:
	if _flash_t > 0.0:
		_flash_t -= delta
		if _flash_t <= 0.0:
			mesh.material_overlay = null


func _die() -> void:
	_set_lock(null)
	_set_state(State.DEAD)
	_dead_t = 0.0
	visual.rotation.z = 0.0
	died.emit()
	create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(visual, "scale", Vector3(1.0, 0.1, 1.0), 0.35)


func _tick_dead(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= SIMPLE_GRAVITY * delta
	velocity.x = move_toward(velocity.x, 0.0, deceleration * delta)
	velocity.z = move_toward(velocity.z, 0.0, deceleration * delta)
	move_and_slide()
	_dead_t += delta
	if _dead_t >= respawn_delay:
		_respawn()


func _respawn() -> void:
	global_position = spawn_point
	reset_physics_interpolation()
	velocity = Vector3.ZERO
	visual.scale = Vector3.ONE
	health = max_health
	stamina = max_stamina
	_invuln = 1.0
	state = State.FREE
	_pose_weapon(WEAPON_REST, 0.15)
	health_changed.emit(health, max_health)
	respawned.emit()


# --- Stamina ------------------------------------------------------------------------------

## Like Souls games: any action is allowed while stamina is above zero, even if it costs more
## than you have (stamina just bottoms out at 0). At 0 you must wait for it to refill.
func _spend(cost: float) -> bool:
	if stamina <= 0.0:
		return false
	stamina = maxf(stamina - cost, 0.0)
	_regen_timer = regen_delay
	return true


func _update_stamina(delta: float) -> void:
	_regen_timer -= delta
	if _regen_timer <= 0.0 and state != State.ATTACK and state != State.DODGE and state != State.FATAL:
		var rate := stamina_regen * (guard_regen_factor if state == State.GUARD else 1.0)
		stamina = minf(stamina + rate * delta, max_stamina)


# --- Guard --------------------------------------------------------------------------------

## Hold guard to block. Raising it cancels attack windup/follow-through (not the hit window
## itself). The guard's "age" decides perfect guards, so tapping it right before an impact is
## the skill; turtling with it held just soaks hits for stamina.
func _update_guard() -> void:
	var want := Input.is_action_pressed("guard")
	if want and (state == State.FREE or (state == State.ATTACK and _phase != Phase.ACTIVE)):
		_set_state(State.GUARD)
		_guard_started = _clock
		_pose_weapon(WEAPON_GUARD, 0.06)
	elif state == State.GUARD and not want:
		_set_state(State.FREE)


func _pose_weapon(pose: Vector3, time: float) -> void:
	if _weapon_tween:
		_weapon_tween.kill()
	_weapon_tween = create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS)
	_weapon_tween.tween_property(weapon_pivot, "rotation_degrees", pose, time)


## The hit came from the front half (knockback points away from the attacker).
func _is_facing_threat(knockback: Vector3) -> bool:
	if knockback.length() < 0.01:
		return true
	return _facing().dot(-knockback.normalized()) > 0.0


func _blocked(damage: int, knockback: Vector3) -> void:
	_spend(damage * guard_stamina_mult)
	health = maxi(health - ceili(damage * guard_damage_taken), 0)
	health_changed.emit(health, max_health)
	velocity.x = knockback.x * 0.35
	velocity.z = knockback.z * 0.35
	_invuln = 0.2
	camera_rig.shake(shake_strength * 1.2)
	_spark(Color(1.0, 0.8, 0.5), 0.45)
	if health == 0:
		_die()


func _perfect_guard(attacker: Node3D) -> void:
	_invuln = 0.25
	_regen_timer = 0.0
	stamina = minf(stamina + perfect_stamina, max_stamina)  # small reward on top of losing nothing
	var foe := attacker as Combatant
	if foe:
		foe.apply_poise(perfect_poise)
	_spark(Color(1.0, 1.0, 0.85), 0.9)
	popup.emit("Perfect Guard")
	camera_rig.shake(shake_strength * 1.5)
	HitStop.request(0.09)


func _guard_break() -> void:
	_stun(guard_break_time, 0.25)  # visibly off-balance
	_stun_broken = true
	popup.emit("Guard Broken")
	_pose_weapon(WEAPON_BROKEN, 0.1)


## Quick bright flash at the blade: our stand-in for sparks until we have real VFX.
func _spark(color: Color, size: float) -> void:
	var s := MeshInstance3D.new()
	var m := SphereMesh.new()
	m.radius = 0.5
	m.height = 1.0
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = color
	m.material = mat
	s.mesh = m
	s.top_level = true
	add_child(s)
	s.global_position = global_position + CHEST + _facing() * 0.6
	s.reset_physics_interpolation()
	s.scale = Vector3.ONE * size * 0.2
	var t := create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).set_parallel(true)
	t.tween_property(s, "scale", Vector3.ONE * size, 0.12)
	t.tween_property(mat, "albedo_color:a", 0.0, 0.15)
	t.chain().tween_callback(s.queue_free)


# --- Fatal attack -------------------------------------------------------------------------

func _find_fatal_target() -> Combatant:
	var candidates: Array[Combatant] = []
	if _lock_target:
		candidates.append(_lock_target)
	else:
		for node in get_tree().get_nodes_in_group("enemy"):
			var c := node as Combatant
			if c:
				candidates.append(c)
	for e in candidates:
		if not e.is_groggy():
			continue
		var d := e.global_position - global_position
		d.y = 0.0
		if d.length() <= fatal_range and not is_walled_off_from(e):
			return e
	return null


## The payoff for breaking an enemy's poise: a big, slow, heavy blow with a long freeze.
## A committed move: you are rooted until it finishes.
func _start_fatal(target: Combatant) -> void:
	_set_state(State.FATAL)
	_fatal_target = target
	_fatal_t = 0.0
	_fatal_stage = 0
	velocity = Vector3.ZERO
	_fatal_dir = target.global_position - global_position
	_fatal_dir.y = 0.0
	pivot.rotation.y = _yaw_of(_fatal_dir)
	# Step in to striking distance, moved by physics so it never pushes through walls.
	var stand := target.global_position - _fatal_dir.normalized() * 1.3
	_fatal_step = (stand - global_position) / FATAL_STEP_TIME
	_fatal_step.y = 0.0
	_pose_weapon(Vector3(110, 0, 0), 0.18)


func _tick_fatal(delta: float) -> void:
	_fatal_t += delta
	var step := _fatal_step if _fatal_t <= FATAL_STEP_TIME else Vector3.ZERO
	velocity.x = step.x
	velocity.z = step.z
	_apply_jump_and_gravity(delta, false)
	move_and_slide()
	if _fatal_stage == 0 and _fatal_t >= FATAL_STRIKE_AT:
		_fatal_stage = 1
		_pose_weapon(Vector3(-60, 0, 0), 0.07)
	elif _fatal_stage == 1 and _fatal_t >= FATAL_IMPACT_AT:
		_fatal_stage = 2
		if not is_instance_valid(_fatal_target) or not _fatal_target.is_groggy():
			_set_state(State.FREE)  # target vanished or recovered mid-swing: whiff, don't get stuck
			_pose_weapon(WEAPON_REST, 0.2)
			return
		_fatal_target.take_fatal(fatal_damage, _fatal_dir.normalized() * 8.0)
		popup.emit("Fatal Attack")
		camera_rig.shake(shake_strength * 4.0)
		_spark(Color(1.0, 0.35, 0.2), 1.3)
		HitStop.request(FATAL_FREEZE)
	elif _fatal_stage == 2 and _fatal_t >= FATAL_END_AT:
		_set_state(State.FREE)
		_pose_weapon(WEAPON_REST, 0.2)


# --- Dodge --------------------------------------------------------------------------------

## Roll in the input direction; with no input, a backstep. Cancels attack follow-through;
## pressed during a swing's hit window it's buffered until the window ends.
func _try_dodge() -> void:
	if state in [State.DODGE, State.DEAD, State.STUN, State.FATAL]:
		return
	if _in_hit_window():
		_dodge_queued = true
		return
	_dodge_queued = false
	if not is_on_floor() or not _spend(dodge_cost):
		return
	_set_state(State.DODGE)
	var backstep := _last_input_dir.length() < 0.01
	_dodge_dir = -_facing() if backstep else _last_input_dir.normalized()
	_dodge_t = 0.0
	if not backstep:
		# Roll visual: face the roll direction and tumble forward one full turn.
		pivot.rotation.y = _yaw_of(_dodge_dir)
		_roll_tween = create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS)
		_roll_tween.tween_property(visual, "rotation:x", -TAU, dodge_time * 0.9) \
			.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)


func _tick_dodge(delta: float) -> void:
	_dodge_t += delta
	# Speed starts high and falls to zero; this curve covers exactly dodge_distance.
	var speed := 2.0 * dodge_distance / dodge_time * maxf(1.0 - _dodge_t / dodge_time, 0.0)
	velocity.x = _dodge_dir.x * speed
	velocity.z = _dodge_dir.z * speed
	if not is_on_floor():
		velocity.y -= SIMPLE_GRAVITY * delta
	move_and_slide()
	if _dodge_t >= dodge_time:
		var attack_next := _attack_after_dodge
		_set_state(State.FREE)
		if attack_next:
			_on_attack_pressed()  # the same choice as a normal press: Fatal Attack or combo


# --- Lock-on ------------------------------------------------------------------------------

## Picks the enemy that is close AND near the center of the camera view.
func _find_lock_target() -> Combatant:
	var cam_fwd := -camera_rig.camera.global_transform.basis.z
	cam_fwd.y = 0.0
	cam_fwd = cam_fwd.normalized()
	var best: Combatant = null
	var best_score := INF
	for node in get_tree().get_nodes_in_group("enemy"):
		var e := node as Combatant
		if e == null or not e.is_alive():
			continue
		var d := e.global_position - global_position
		d.y = 0.0
		var dist := d.length()
		if dist > lock_range:
			continue
		var score := dist - lock_center_weight * cam_fwd.dot(d / maxf(dist, 0.001))
		if score < best_score:
			best_score = score
			best = e
	return best


## side: +1 = to the right of the current target on screen, -1 = left. Picks the smallest turn.
func _find_side_target(side: float) -> Combatant:
	var current_yaw := _yaw_of(_to_target())
	var best: Combatant = null
	var best_turn := INF
	for node in get_tree().get_nodes_in_group("enemy"):
		var e := node as Combatant
		if e == null or e == _lock_target or not e.is_alive():
			continue
		var d := e.global_position - global_position
		d.y = 0.0
		if d.length() > lock_range:
			continue
		# Yaw grows counter-clockwise (to the left), so "right" means a negative difference.
		var turn := angle_difference(current_yaw, _yaw_of(d)) * -side
		if turn > 0.0 and turn < best_turn:
			best_turn = turn
			best = e
	return best


func _switch_target(side: float) -> void:
	var next := _find_side_target(side)
	if next:
		_set_lock(next)
		_flick_cooldown = flick_cooldown
	_flick = 0.0


## Right stick pushed hard sideways while locked on switches target; it must return to the
## center before it can switch again.
func _update_stick_switch() -> void:
	var x := Input.get_axis("look_left", "look_right")
	if absf(x) < 0.3:
		_stick_centered = true
	elif _stick_centered and absf(x) >= stick_flick and _lock_target and state != State.DEAD:
		_stick_centered = false
		_switch_target(signf(x))


func _set_lock(target: Combatant) -> void:
	# Drop the lock automatically if the target leaves the scene (freed, level unloaded), so
	# nothing ever reads a freed node between physics ticks.
	if is_instance_valid(_lock_target) and _lock_target.tree_exiting.is_connected(_on_lock_target_exiting):
		_lock_target.tree_exiting.disconnect(_on_lock_target_exiting)
	if target and not target.tree_exiting.is_connected(_on_lock_target_exiting):
		target.tree_exiting.connect(_on_lock_target_exiting)
	_lock_target = target
	camera_rig.lock_target = target
	_flick = 0.0
	_lock_marker.visible = target != null
	if target:
		_lock_marker.global_position = target.global_position + Vector3.UP * target.aim_height
		_lock_marker.reset_physics_interpolation()


func _on_lock_target_exiting() -> void:
	_set_lock(null)


func _update_lock() -> void:
	if _lock_target == null:
		return
	if not _lock_target.is_alive() or _to_target().length() > lock_break_range:
		_set_lock(null)
		return
	_lock_marker.global_position = _lock_target.global_position + Vector3.UP * _lock_target.aim_height


func _to_target() -> Vector3:
	var d := _lock_target.global_position - global_position
	d.y = 0.0
	return d


func _build_lock_marker() -> void:
	_lock_marker = MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = 0.09
	s.height = 0.18
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(1, 0.25, 0.15)
	m.no_depth_test = true
	m.render_priority = 10
	s.material = m
	_lock_marker.mesh = s
	_lock_marker.top_level = true
	_lock_marker.visible = false
	add_child(_lock_marker)


func _facing() -> Vector3:
	return -pivot.global_transform.basis.z


func _yaw_of(dir: Vector3) -> float:
	return atan2(-dir.x, -dir.z)
