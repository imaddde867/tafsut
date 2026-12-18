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
@export var windup := 0.09         ## Seconds of anticipation before the blade moves.
@export var active_time := 0.11    ## Seconds the swing can hit.
@export var recovery := 0.22       ## Seconds after the swing before you can act freely.
@export var attack_move_factor := 0.15  ## Movement speed allowed while attacking.
@export var lunge_speed := 3.5     ## Forward step during each swing.
@export var hit_stop := 0.06       ## Real seconds the game freezes on impact (x1.6 for the finisher).
@export var shake_strength := 0.07 ## Camera shake on impact, meters (x2 for the finisher).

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
var _active := false
var _queued := false
var _combo_index := 0
var _hit_this_swing: Array[Node] = []
var _shake := 0.0
var _last_input_dir := Vector3.ZERO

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
	elif event.is_action_pressed("attack"):
		if _attacking:
			_queued = true  # buffered: the next combo hit fires when this swing ends
		else:
			_do_combo()


func _physics_process(delta: float) -> void:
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
	if Input.is_action_just_pressed("jump") and not _attacking:
		_buffer_timer = jump_buffer

	if _buffer_timer > 0.0 and _coyote_timer > 0.0:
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

func _do_combo() -> void:
	_attacking = true
	_combo_index = 0
	while true:
		_queued = false
		await _swing(_combo_index)
		if _queued and _combo_index < SWING_POSES.size() - 1:
			_combo_index += 1
			continue
		break
	_attacking = false
	_combo_index = 0
	create_tween().tween_property(weapon_pivot, "rotation_degrees", WEAPON_REST, 0.2)


## One swing = windup (anticipation), active (can hit), recovery (vulnerable follow-through).
func _swing(i: int) -> void:
	_hit_this_swing.clear()
	# Snap to face the direction you're pushing, so you can aim each hit of the combo.
	if _last_input_dir.length() > 0.01:
		body.rotation.y = _yaw_of(_last_input_dir)

	var t := create_tween()
	t.tween_property(weapon_pivot, "rotation_degrees", SWING_POSES[i][0], windup) \
		.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	await t.finished

	_active = true
	t = create_tween()
	t.tween_property(weapon_pivot, "rotation_degrees", SWING_POSES[i][1], active_time) \
		.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	await t.finished
	_active = false

	await get_tree().create_timer(recovery).timeout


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


func _facing() -> Vector3:
	return -body.global_transform.basis.z


func _yaw_of(dir: Vector3) -> float:
	return atan2(-dir.x, -dir.z)
