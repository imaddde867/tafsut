extends CharacterBody3D
## Hero controller: camera-relative movement, jump, mouse-orbit camera.
## Tuning values are @export so they can be tweaked live in the Inspector.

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

var _coyote_timer := 0.0
var _buffer_timer := 0.0
var _target_yaw := 0.0
var _target_pitch := 0.0

@onready var body: Node3D = $Body
@onready var camera_arm: SpringArm3D = $CameraArm


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	_target_yaw = camera_arm.rotation.y
	_target_pitch = camera_arm.rotation.x


func _process(delta: float) -> void:
	# Ease the camera toward where the mouse points instead of snapping, for a weightier feel.
	var k := 1.0 - exp(-camera_smoothing * delta)
	camera_arm.rotation.y = lerp_angle(camera_arm.rotation.y, _target_yaw, k)
	camera_arm.rotation.x = lerpf(camera_arm.rotation.x, _target_pitch, k)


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
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED  # click to grab it again


func _physics_process(delta: float) -> void:
	_apply_jump_and_gravity(delta)

	# WASD as a 2D vector, turned into a 3D direction relative to the camera's facing.
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var direction := Vector3(input.x, 0.0, input.y).rotated(Vector3.UP, camera_arm.rotation.y)

	# Accelerate toward the target speed instead of snapping to it.
	var rate := acceleration if direction != Vector3.ZERO else deceleration
	if not is_on_floor():
		rate *= air_control
	var horizontal := Vector3(velocity.x, 0.0, velocity.z).move_toward(direction * move_speed, rate * delta)
	velocity.x = horizontal.x
	velocity.z = horizontal.z
	move_and_slide()

	# Turn only the visual body to face where we move, so the camera stays independent.
	if direction.length() > 0.01:
		var target_yaw := atan2(-direction.x, -direction.z)
		body.rotation.y = lerp_angle(body.rotation.y, target_yaw, 1.0 - exp(-turn_speed * delta))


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
