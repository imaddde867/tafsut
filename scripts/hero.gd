extends CharacterBody3D
## Hero controller: camera-relative movement, jump, mouse-orbit camera, 3-hit melee combo.
## Tuning values are @export so they can be tweaked live in the Inspector.
## Movement values below were approved by Imad on 2026-12-18 ("perfect").

@export_group("Movement")
@export var move_speed := 5.0          ## Run speed, m/s. Classic action-adventure jog.
@export var acceleration := 22.0   ## How fast we reach full speed (m/s per s). Higher = snappier.
@export var deceleration := 30.0   ## How fast we stop when keys are released.
@export var air_control := 0.3     ## Fraction of acceleration available mid-air.
@export var turn_speed := 8.0      ## How fast the body turns to face movement.

@export_group("Jump")
@export var jump_height := 1.2         ## Apex height in meters (full press).
@export var time_to_apex := 0.3        ## Seconds to reach the apex. Lower = snappier.
@export var fall_multiplier := 1.8     ## Falling gravity vs rising gravity. >1 removes the "moon" float.
@export var short_hop_multiplier := 3.0 ## Gravity while rising if jump is released early (short hops).
@export var coyote_time := 0.1         ## Grace period to still jump just after walking off a ledge.
@export var jump_buffer := 0.12        ## A jump pressed this long before landing still fires.

@export_group("Camera")
@export var mouse_sensitivity := 0.0015
@export var camera_smoothing := 12.0  ## How quickly the camera catches up to the mouse. Lower = heavier.
@export var min_pitch_deg := -60.0
@export var max_pitch_deg := 20.0

@export_group("Combat")
@export var combo_damage: Array[int] = [10, 10, 25]          ## Damage of hit 1, 2, 3.
@export var combo_knockback: Array[float] = [2.5, 2.5, 7.0]  ## Push speed (m/s) of hit 1, 2, 3.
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
@export var max_health := 100
@export var invuln_time := 0.6     ## Seconds of invulnerability after being hit.
@export var respawn_delay := 2.0

signal health_changed(current: int, maximum: int)
signal died
signal respawned

const WEAPON_REST := Vector3(-50, 0, 0)
## Start and end pose (degrees) of each swing: right-to-left, left-to-right, overhead.
const SWING_POSES := [
	[Vector3(0, 85, 0), Vector3(0, -80, 0)],
	[Vector3(0, -85, 0), Vector3(0, 80, 0)],
	[Vector3(95, 0, 0), Vector3(-55, 0, 0)],
]

var _coyote_timer := 0.0
var _buffer_timer := 0.0
var _target_yaw := 0.0
var _target_pitch := 0.0

var _attacking := false
var _combo_id := 0            ## Bumped to cancel the running combo (e.g. by jumping).
var _swing_tween: Tween
var _active := false
var _queued := false
var _combo_index := 0
var _hit_this_swing: Array[Node] = []
var _shake := 0.0
var _last_input_dir := Vector3.ZERO

var health := 0
var _invuln := 0.0
var _dead := false
var _spawn := Vector3.ZERO
var _hurt_material := StandardMaterial3D.new()

@onready var body: Node3D = $Body
@onready var camera_arm: SpringArm3D = $CameraArm
@onready var camera: Camera3D = $CameraArm/Camera
@onready var weapon_pivot: Node3D = $Body/WeaponPivot
@onready var hitbox: Area3D = $Body/Hitbox


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	_target_yaw = camera_arm.rotation.y
	_target_pitch = camera_arm.rotation.x
	weapon_pivot.rotation_degrees = WEAPON_REST
	add_to_group("player")
	health = max_health
	_spawn = global_position
	_hurt_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_hurt_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_hurt_material.albedo_color = Color(1, 0.1, 0.05, 0.7)


func _process(delta: float) -> void:
	# Ease the camera toward where the mouse points instead of snapping, for a weightier feel.
	var k := 1.0 - exp(-camera_smoothing * delta)
	camera_arm.rotation.y = lerp_angle(camera_arm.rotation.y, _target_yaw, k)
	camera_arm.rotation.x = lerpf(camera_arm.rotation.x, _target_pitch, k)

	# Camera shake decays quickly after a hit.
	if _shake > 0.001:
		camera.h_offset = randf_range(-_shake, _shake)
		camera.v_offset = randf_range(-_shake, _shake)
		_shake = lerpf(_shake, 0.0, 1.0 - exp(-18.0 * delta))
	else:
		_shake = 0.0
		camera.h_offset = 0.0
		camera.v_offset = 0.0


func _unhandled_input(event: InputEvent) -> void:
	var captured := Input.mouse_mode == Input.MOUSE_MODE_CAPTURED
	if event is InputEventMouseMotion and captured:
		_target_yaw -= event.relative.x * mouse_sensitivity
		_target_pitch = clampf(
			_target_pitch - event.relative.y * mouse_sensitivity,
			deg_to_rad(min_pitch_deg), deg_to_rad(max_pitch_deg))
	elif event.is_action_pressed("ui_cancel"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE  # Esc frees the mouse
	elif event is InputEventMouseButton and event.pressed and not captured:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED  # click to grab it again (does not attack)
	elif _dead:
		return
	elif event.is_action_pressed("attack"):
		if _attacking:
			_queued = true  # buffered: the next combo hit fires when this swing ends
		else:
			_do_combo()


func _physics_process(delta: float) -> void:
	_invuln -= delta
	if _dead:
		velocity.y -= 25.0 * delta if not is_on_floor() else 0.0
		velocity.x = move_toward(velocity.x, 0.0, deceleration * delta)
		velocity.z = move_toward(velocity.z, 0.0, deceleration * delta)
		move_and_slide()
		return
	_apply_jump_and_gravity(delta)

	# WASD as a 2D vector, turned into a 3D direction relative to the camera's facing.
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var direction := Vector3(input.x, 0.0, input.y).rotated(Vector3.UP, camera_arm.rotation.y)
	_last_input_dir = direction

	# Accelerate toward the target speed instead of snapping to it.
	var target := direction * move_speed
	if _attacking:
		target *= attack_move_factor
		if _active:
			target += _facing() * lunge_speed
	var rate := acceleration if target != Vector3.ZERO else deceleration
	if not is_on_floor():
		rate *= air_control
	var horizontal := Vector3(velocity.x, 0.0, velocity.z).move_toward(target, rate * delta)
	velocity.x = horizontal.x
	velocity.z = horizontal.z
	move_and_slide()

	# Turn only the visual body to face where we move, so the camera stays independent.
	if direction.length() > 0.01 and not _attacking:
		body.rotation.y = lerp_angle(body.rotation.y, _yaw_of(direction), 1.0 - exp(-turn_speed * delta))

	if _active:
		_check_hits()


## Jump physics are derived from height and time, which are easier to reason about than raw
## gravity numbers: gravity = 2h / t^2, launch speed = 2h / t.
func _apply_jump_and_gravity(delta: float) -> void:
	var rise_gravity := 2.0 * jump_height / (time_to_apex * time_to_apex)
	var jump_speed := 2.0 * jump_height / time_to_apex

	if is_on_floor():
		_coyote_timer = coyote_time
	else:
		_coyote_timer -= delta
	_buffer_timer -= delta
	if Input.is_action_just_pressed("jump"):
		_buffer_timer = jump_buffer

	if _buffer_timer > 0.0 and _coyote_timer > 0.0:
		if _attacking:
			_cancel_attack()  # jumping cancels the swing: movement always wins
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


# --- Combat -------------------------------------------------------------------------------

## Combo flow: a click during a swing is buffered and fires the instant that swing's hit
## window ends (no waiting for the follow-through). A click during the follow-through
## cancels it immediately. Only if you stop clicking do you play out the recovery.
## After the finisher the chain loops back to hit 1.
func _do_combo() -> void:
	_attacking = true
	_combo_index = 0
	var my_id := _combo_id
	var chained := false
	while true:
		_queued = false
		await _swing(_combo_index, chained)
		if my_id != _combo_id:
			return  # cancelled; _cancel_attack already cleaned up
		if not _queued:
			_queued = await _recovery_wait()
		if my_id != _combo_id:
			return
		if not _queued:
			break
		_combo_index = (_combo_index + 1) % SWING_POSES.size()
		chained = true
	_attacking = false
	_combo_index = 0
	create_tween().tween_property(weapon_pivot, "rotation_degrees", WEAPON_REST, 0.15)


## One swing = windup (anticipation) then active (can hit).
func _swing(i: int, chained: bool) -> void:
	_hit_this_swing.clear()
	# Attacks go where the camera looks, not where you happen to be walking.
	body.rotation.y = camera_arm.rotation.y

	var my_id := _combo_id
	_swing_tween = create_tween()
	_swing_tween.tween_property(weapon_pivot, "rotation_degrees", SWING_POSES[i][0], chain_windup if chained else windup) \
		.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	await _swing_tween.finished
	if my_id != _combo_id:
		return

	_active = true
	_swing_tween = create_tween()
	_swing_tween.tween_property(weapon_pivot, "rotation_degrees", SWING_POSES[i][1], active_time) \
		.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	await _swing_tween.finished
	_active = false


## Stops the combo immediately (used by jump; later by dodge and stagger).
func _cancel_attack() -> void:
	_combo_id += 1
	_attacking = false
	_active = false
	_queued = false
	_combo_index = 0
	if _swing_tween and _swing_tween.is_running():
		_swing_tween.pause()
		_swing_tween.custom_step(10.0)  # finish instantly so the awaiting swing returns
	create_tween().tween_property(weapon_pivot, "rotation_degrees", WEAPON_REST, 0.12)


## Waits out the follow-through. Returns true if a click arrived (chain on), false if it
## ran out or the player moved away (cancel).
func _recovery_wait() -> bool:
	var elapsed := 0.0
	while elapsed < recovery:
		await get_tree().process_frame
		elapsed += get_process_delta_time()
		if not _attacking:
			return false
		if _queued:
			return true
		if elapsed >= move_cancel_after and _last_input_dir.length() > 0.01:
			return false
	return false


func _check_hits() -> void:
	for target in hitbox.get_overlapping_bodies():
		if target in _hit_this_swing or not target.has_method("take_hit"):
			continue
		_hit_this_swing.append(target)
		var push := target.global_position - global_position
		push.y = 0.0
		var finisher := _combo_index == SWING_POSES.size() - 1
		target.take_hit(combo_damage[_combo_index], push.normalized() * combo_knockback[_combo_index])
		_impact(finisher)


## Hit stop + camera shake: the two cheapest, strongest tools for making hits feel heavy.
func _impact(finisher: bool) -> void:
	_shake = shake_strength * (2.0 if finisher else 1.0)
	Engine.time_scale = 0.05
	# ignore_time_scale = true, so this timer runs in real time while the game is frozen.
	await get_tree().create_timer(hit_stop * (1.6 if finisher else 1.0), true, false, true).timeout
	Engine.time_scale = 1.0


# --- Health ---------------------------------------------------------------------------

## Called by enemies. Knockback goes straight into velocity; normal acceleration then
## brakes it, so being hit pushes you without taking control away for long.
func take_hit(damage: int, knockback: Vector3) -> void:
	if _dead or _invuln > 0.0:
		return
	health = maxi(health - damage, 0)
	_invuln = invuln_time
	velocity.x = knockback.x
	velocity.z = knockback.z
	health_changed.emit(health, max_health)
	_impact(false)
	_shake = shake_strength * 3.0
	_hurt_flash()
	if health == 0:
		_die()


func is_dead() -> bool:
	return _dead


func _hurt_flash() -> void:
	body.material_overlay = _hurt_material
	await get_tree().create_timer(0.12).timeout
	body.material_overlay = null


func _die() -> void:
	_dead = true
	_queued = false
	died.emit()
	create_tween().tween_property(body, "scale", Vector3(1.0, 0.1, 1.0), 0.35)
	await get_tree().create_timer(respawn_delay).timeout
	global_position = _spawn
	velocity = Vector3.ZERO
	body.scale = Vector3.ONE
	health = max_health
	_invuln = 1.0
	_dead = false
	health_changed.emit(health, max_health)
	respawned.emit()


func _facing() -> Vector3:
	return -body.global_transform.basis.z


func _yaw_of(dir: Vector3) -> float:
	return atan2(-dir.x, -dir.z)
