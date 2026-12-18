extends CharacterBody3D
## Hero controller: camera-relative movement, jump, mouse-orbit camera.
## Tuning values are @export so they can be tweaked live in the Inspector.

@export_group("Movement")
@export var move_speed := 7.0
@export var acceleration := 60.0   ## How fast we reach full speed. Higher = snappier.
@export var deceleration := 80.0   ## How fast we stop when keys are released.
@export var air_control := 0.3     ## Fraction of acceleration available mid-air.
@export var turn_speed := 14.0     ## How fast the body turns to face movement.
@export var jump_velocity := 6.5

@export_group("Camera")
@export var mouse_sensitivity := 0.003
@export var min_pitch_deg := -60.0
@export var max_pitch_deg := 20.0

var gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")

@onready var body: Node3D = $Body
@onready var camera_arm: SpringArm3D = $CameraArm


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _unhandled_input(event: InputEvent) -> void:
	var captured := Input.mouse_mode == Input.MOUSE_MODE_CAPTURED
	if event is InputEventMouseMotion and captured:
		camera_arm.rotation.y -= event.relative.x * mouse_sensitivity
		camera_arm.rotation.x = clampf(
			camera_arm.rotation.x - event.relative.y * mouse_sensitivity,
			deg_to_rad(min_pitch_deg), deg_to_rad(max_pitch_deg))
	elif event.is_action_pressed("ui_cancel"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE  # Esc frees the mouse
	elif event is InputEventMouseButton and event.pressed and not captured:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED  # click to grab it again


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= gravity * delta
	elif Input.is_action_just_pressed("jump"):
		velocity.y = jump_velocity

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
