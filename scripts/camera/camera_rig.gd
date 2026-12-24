class_name CameraRig
extends Node3D
## Third-person camera rig, framed like Lies of P: close, nearly level, hero almost centered.
## The pivot trails the target slightly (softer vertically), turns toward the mouse/right
## stick or the lock target with easing, and a sphere cast keeps the camera out of walls:
## it snaps in instantly when blocked and slides back out gently.
##
## Separate from the hero so cutscenes, death cams and boss framing can drive it later.
## Values approved by Imad on 2026-12-18 ("lgtm"); don't change without asking.

@export var target: Node3D  ## What the camera follows. Empty = the parent node.

@export_group("Look")
@export var mouse_sensitivity := 0.0015
@export var stick_sensitivity := 2.6   ## Radians per second at full right-stick deflection.
@export var camera_smoothing := 12.0   ## How quickly the camera catches up to the mouse. Lower = heavier.
@export var min_pitch_deg := -60.0
@export var max_pitch_deg := 20.0
@export var default_pitch_deg := -5.0  ## Starting tilt: barely looking down.

@export_group("Framing")
@export var camera_distance := 2.8    ## Meters behind the pivot.
@export var pivot_height := 1.6       ## Pivot height above the feet (about the neck).
@export var shoulder_offset := 0.15   ## Meters to the right of the target's center.
@export var camera_fov := 52.0        ## Vertical field of view in degrees.
@export var follow_smoothing := 22.0  ## How tightly the pivot follows sideways. Lower = more lag.
@export var vertical_smoothing := 8.0 ## Softer vertically, so jumps and steps don't jolt the view.

@export_group("Collision")
@export var collision_radius := 0.25  ## Camera keeps this far from walls.
@export var zoom_return_speed := 4.0  ## How gently the camera slides back out after a wall pushed it in.
@export_flags_3d_physics var collision_mask := 1  ## World only: characters never shove the camera.

@export_group("Lock-on")
@export var lock_smoothing := 7.0     ## Camera turn speed while locked on. Lower = calmer.
@export var lock_pitch_deg := -2.0    ## Extra downward tilt while locked on (added to aiming at the target).
@export var lock_distance := 3.4      ## Locked on, the camera pulls back a bit to show both fighters...
@export var lock_shoulder := 0.85     ## ...and slides right so the hero doesn't hide the enemy.
@export var lock_min_pitch_deg := -30.0
@export var lock_max_pitch_deg := 10.0
@export var lock_aim_height := 1.3    ## Aims at the target's chest.
@export var giant_distance := 1.7     ## Extra metres behind the hero while someone much taller is fighting.

## Set by whoever owns the lock-on (the hero). While set, the camera aims itself at it.
var lock_target: Node3D

var _target_yaw := 0.0
var _target_pitch := 0.0
var _cam_frac := 1.0    ## 0..1 of the arm length currently free of walls.
var _lock_blend := 0.0  ## 0 = free framing, 1 = lock-on framing (eased between).
var _giant := 0.0       ## 1 = pulled back to show a giant (eased).
var _shake := 0.0
var _query := PhysicsShapeQueryParameters3D.new()

@onready var camera: Camera3D = $Camera


## Stands behind the target at once, without gliding there.
func jump_to(yaw: float) -> void:
	_target_yaw = yaw
	_target_pitch = deg_to_rad(default_pitch_deg)
	rotation = Vector3(_target_pitch, yaw, 0.0)
	global_position = target.global_position + Vector3(0, pivot_height, 0)


func _ready() -> void:
	if target == null:
		target = get_parent() as Node3D
	top_level = true  # the rig follows the target itself (smoothed), see _update_camera
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF  # moved every frame
	_target_yaw = target.global_rotation.y
	_target_pitch = deg_to_rad(default_pitch_deg)
	rotation = Vector3(_target_pitch, _target_yaw, 0.0)
	global_position = target.global_position + Vector3(0, pivot_height, 0)
	camera.fov = camera_fov
	_query.shape = SphereShape3D.new()
	if target is CollisionObject3D:
		_query.exclude = [(target as CollisionObject3D).get_rid()]
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


## Current (smoothed) facing of the camera. Movement and attacks are relative to this.
func yaw() -> float:
	return rotation.y


func shake(amount: float) -> void:
	_shake = amount


func is_locked() -> bool:
	return is_instance_valid(lock_target)


func _unhandled_input(event: InputEvent) -> void:
	var captured := Input.mouse_mode == Input.MOUSE_MODE_CAPTURED
	var motion := event as InputEventMouseMotion
	if motion:
		if captured and not is_locked():  # while locked on, the camera aims itself at the target
			# screen_relative: real mouse pixels, so the window size never changes the approved mouse feel.
			var speed := mouse_sensitivity * PlayerSettings.mouse / 100.0
			_look(-motion.screen_relative.x * speed, -motion.screen_relative.y * speed)
		return  # not handled: the hero also reads motion for lock-on flicks
	if event is InputEventMouseButton and (event as InputEventMouseButton).pressed and not captured:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		get_viewport().set_input_as_handled()  # this click only grabs the mouse, it doesn't attack


func _look(yaw_delta: float, pitch_delta: float) -> void:
	_target_yaw += yaw_delta
	_target_pitch = clampf(_target_pitch + pitch_delta, deg_to_rad(min_pitch_deg), deg_to_rad(max_pitch_deg))


func _physics_process(_delta: float) -> void:
	# Lock-on aim is computed at the physics rate from physics positions, like the hero's moves.
	if not is_locked():
		return
	var to := lock_target.global_position - target.global_position
	to.y = 0.0
	if to.length() > 0.001:
		_target_yaw = atan2(-to.x, -to.z)
	# Tilt to frame the target's chest, plus a little downward look so the hero stays in view.
	var look := lock_target.global_position + Vector3(0, _aim_height(), 0) - global_position
	var flat := Vector2(look.x, look.z).length()
	_target_pitch = clampf(atan2(look.y, maxf(flat, 0.5)) + deg_to_rad(lock_pitch_deg),
		deg_to_rad(lock_min_pitch_deg), deg_to_rad(lock_max_pitch_deg))


func _process(delta: float) -> void:
	var stick := Input.get_vector("look_left", "look_right", "look_up", "look_down")
	if stick != Vector2.ZERO and not is_locked():
		_look(-stick.x * stick_sensitivity * delta, -stick.y * stick_sensitivity * delta)
	_update_camera(delta)

	# Camera shake decays quickly after a hit.
	if _shake > 0.001:
		camera.h_offset = randf_range(-_shake, _shake)
		camera.v_offset = randf_range(-_shake, _shake)
		_shake = lerpf(_shake, 0.0, 1.0 - exp(-18.0 * delta))
	else:
		_shake = 0.0
		camera.h_offset = 0.0
		camera.v_offset = 0.0


func _aim_height() -> float:
	var other := lock_target as Combatant
	return other.aim_height if other else lock_aim_height


func _giant_near() -> bool:
	for n in get_tree().get_nodes_in_group("enemy"):
		var brute := n as Brute
		if brute and brute.size > 1.5 and brute.is_hunting() and brute.global_position.distance_to(target.global_position) < 16.0:
			return true
	return false


func _update_camera(delta: float) -> void:
	# Follow the target's interpolated (smooth, per-frame) position, not the 60 Hz physics one:
	# chasing the stepped position from _process is what made the hero vibrate on screen.
	var goal := target.get_global_transform_interpolated().origin + Vector3(0, pivot_height, 0)
	var p := global_position
	if p.distance_to(goal) > 3.0:
		p = goal  # respawn / teleport: don't swoop across the map
	else:
		var kh := 1.0 - exp(-follow_smoothing * delta)
		var kv := 1.0 - exp(-vertical_smoothing * delta)
		p = Vector3(lerpf(p.x, goal.x, kh), lerpf(p.y, goal.y, kv), lerpf(p.z, goal.z, kh))
	global_position = p

	var locked := is_locked()
	var k := 1.0 - exp(-(lock_smoothing if locked else camera_smoothing) * delta)
	rotation.y = lerp_angle(rotation.y, _target_yaw, k)
	rotation.x = lerpf(rotation.x, _target_pitch, k)
	rotation.z = 0.0

	_giant = move_toward(_giant, 1.0 if _giant_near() else 0.0, delta * 0.7)
	_lock_blend = move_toward(_lock_blend, 1.0 if locked else 0.0, delta * 2.5)
	var t := smoothstep(0.0, 1.0, _lock_blend)
	var local := Vector3(lerpf(shoulder_offset, lock_shoulder, t), 0.0, lerpf(camera_distance, lock_distance, t) + giant_distance * smoothstep(0.0, 1.0, _giant))
	var offset := global_transform.basis * local
	var frac := 1.0
	if is_inside_tree():
		(_query.shape as SphereShape3D).radius = collision_radius
		_query.collision_mask = collision_mask
		_query.transform = Transform3D(Basis(), p)
		_query.motion = offset
		frac = get_world_3d().direct_space_state.cast_motion(_query)[0]
	if frac < _cam_frac:
		_cam_frac = frac
	else:
		_cam_frac = move_toward(_cam_frac, frac, zoom_return_speed * delta / local.length())
	camera.position = local * _cam_frac
