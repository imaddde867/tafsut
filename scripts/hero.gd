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

@export_group("Stamina")
@export var max_stamina := 100.0
@export var stamina_regen := 35.0   ## Per second, once the delay has passed.
@export var regen_delay := 0.6      ## Seconds after spending before stamina refills.
@export var attack_cost := 12.0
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

var stamina := 0.0
var _regen_timer := 0.0
var _dodging := false
var _dodge_t := 0.0
var _dodge_dir := Vector3.ZERO
var _dodge_queued := false
var _attack_after_dodge := false
var _lock_target: Node3D
var _lock_marker: MeshInstance3D
var _flick := 0.0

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
	stamina = max_stamina
	_build_lock_marker()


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
		if _lock_target == null:  # while locked on, the camera yaw follows the target
			_target_yaw -= event.relative.x * mouse_sensitivity
		else:
			# A sideways mouse flick while locked switches to the next target on that side.
			_flick += event.relative.x
			if absf(_flick) > 120.0:
				var next := _find_side_target(signf(_flick))
				if next:
					_set_lock(next)
				_flick = 0.0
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
		if _dodging:
			_attack_after_dodge = true  # buffered: swing the moment the roll ends
		elif _attacking:
			_queued = true  # buffered: the next combo hit fires when this swing ends
		elif stamina > 0.0:
			_do_combo()
	elif event.is_action_pressed("dodge"):
		_try_dodge()
	elif event.is_action_pressed("lock_on"):
		_set_lock(null if _lock_target else _find_lock_target())


func _physics_process(delta: float) -> void:
	_invuln -= delta
	_update_stamina(delta)
	_update_lock()

	# WASD as a 2D vector, turned into a 3D direction relative to the camera's facing.
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var direction := Vector3(input.x, 0.0, input.y).rotated(Vector3.UP, camera_arm.rotation.y)
	_last_input_dir = direction

	if _dead:
		velocity.y -= 25.0 * delta if not is_on_floor() else 0.0
		velocity.x = move_toward(velocity.x, 0.0, deceleration * delta)
		velocity.z = move_toward(velocity.z, 0.0, deceleration * delta)
		move_and_slide()
		return

	if _dodge_queued and not _active:
		_try_dodge()
	if _dodging:
		_process_dodge(delta)
		return

	_apply_jump_and_gravity(delta)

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

	# Turn only the visual body, so the camera stays independent. Locked on: always face the
	# target and strafe around it. Free: face where we move.
	if not _attacking:
		if _lock_target:
			body.rotation.y = lerp_angle(body.rotation.y, _yaw_of(_to_target()), 1.0 - exp(-turn_speed * 1.5 * delta))
		elif direction.length() > 0.01:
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

	if _buffer_timer > 0.0 and _coyote_timer > 0.0 and _spend(jump_cost):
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
		if not _spend(attack_cost):
			break  # out of stamina: the combo ends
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
	# Attacks go at the locked target, else where the camera looks (not where you walk).
	body.rotation.y = _yaw_of(_to_target()) if _lock_target else camera_arm.rotation.y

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
	if _dead or _invuln > 0.0 or is_in_iframes():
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
	_set_lock(null)
	_dodging = false
	body.rotation.x = 0.0
	died.emit()
	create_tween().tween_property(body, "scale", Vector3(1.0, 0.1, 1.0), 0.35)
	await get_tree().create_timer(respawn_delay).timeout
	global_position = _spawn
	velocity = Vector3.ZERO
	body.scale = Vector3.ONE
	health = max_health
	stamina = max_stamina
	_invuln = 1.0
	_dead = false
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
	if _regen_timer <= 0.0 and not _attacking and not _dodging:
		stamina = minf(stamina + stamina_regen * delta, max_stamina)


# --- Dodge --------------------------------------------------------------------------------

## Roll in the input direction; with no input, a backstep. Cancels attack follow-through;
## pressed during a swing's hit window it's buffered until the window ends.
func _try_dodge() -> void:
	if _dodging or _dead:
		return
	if _active:
		_dodge_queued = true
		return
	_dodge_queued = false
	if not is_on_floor() or not _spend(dodge_cost):
		return
	if _attacking:
		_cancel_attack()
	var backstep := _last_input_dir.length() < 0.01
	_dodge_dir = -_facing() if backstep else _last_input_dir.normalized()
	_dodging = true
	_dodge_t = 0.0
	if not backstep:
		# Roll visual: face the roll direction and tumble forward one full turn.
		body.rotation.y = _yaw_of(_dodge_dir)
		create_tween().tween_property(body, "rotation:x", -TAU, dodge_time * 0.9) \
			.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)


func _process_dodge(delta: float) -> void:
	_dodge_t += delta
	# Speed starts high and falls to zero; this curve covers exactly dodge_distance.
	var speed := 2.0 * dodge_distance / dodge_time * maxf(1.0 - _dodge_t / dodge_time, 0.0)
	velocity.x = _dodge_dir.x * speed
	velocity.z = _dodge_dir.z * speed
	if not is_on_floor():
		velocity.y -= 25.0 * delta
	move_and_slide()
	if _dodge_t >= dodge_time:
		_dodging = false
		body.rotation.x = 0.0
		if _attack_after_dodge:
			_attack_after_dodge = false
			if stamina > 0.0:
				_do_combo()


func is_in_iframes() -> bool:
	return _dodging and _dodge_t >= iframe_start and _dodge_t <= iframe_end


# --- Lock-on ------------------------------------------------------------------------------

## Picks the enemy that is close AND near the center of the camera view.
func _find_lock_target() -> Node3D:
	var cam_fwd := -camera.global_transform.basis.z
	cam_fwd.y = 0.0
	cam_fwd = cam_fwd.normalized()
	var best: Node3D = null
	var best_score := INF
	for e in get_tree().get_nodes_in_group("enemy"):
		if not e.has_method("is_alive") or not e.is_alive():
			continue
		var d: Vector3 = e.global_position - global_position
		d.y = 0.0
		var dist := d.length()
		if dist > lock_range:
			continue
		var score := dist - 6.0 * cam_fwd.dot(d / maxf(dist, 0.001))
		if score < best_score:
			best_score = score
			best = e
	return best


## side: +1 = to the right of the current target on screen, -1 = left. Picks the smallest turn.
func _find_side_target(side: float) -> Node3D:
	var current_yaw := _yaw_of(_to_target())
	var best: Node3D = null
	var best_turn := INF
	for e in get_tree().get_nodes_in_group("enemy"):
		if e == _lock_target or not e.has_method("is_alive") or not e.is_alive():
			continue
		var d: Vector3 = e.global_position - global_position
		d.y = 0.0
		if d.length() > lock_range:
			continue
		# Yaw grows counter-clockwise (to the left), so "right" means a negative difference.
		var turn := angle_difference(current_yaw, _yaw_of(d)) * -side
		if turn > 0.0 and turn < best_turn:
			best_turn = turn
			best = e
	return best


func _set_lock(target: Node3D) -> void:
	_lock_target = target
	_flick = 0.0
	_lock_marker.visible = target != null


func _update_lock() -> void:
	if _lock_target == null:
		return
	if not is_instance_valid(_lock_target) or not _lock_target.is_alive() \
			or _to_target().length() > lock_break_range:
		_set_lock(null)
		return
	_target_yaw = _yaw_of(_to_target())
	_lock_marker.global_position = _lock_target.global_position + Vector3(0, 1.3, 0)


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
	return -body.global_transform.basis.z


func _yaw_of(dir: Vector3) -> float:
	return atan2(-dir.x, -dir.z)
