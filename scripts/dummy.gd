extends CharacterBody3D
## Training dummy: takes hits, flashes, gets knocked back, falls over at 0 HP and respawns.

@export var max_health := 100
@export var knockback_friction := 14.0  ## How fast knockback slides to a stop (m/s per s).
@export var respawn_time := 1.5
@export var gravity := 25.0

var health := 0
var _knockback := Vector3.ZERO
var _home := Vector3.ZERO
var _flash_material := StandardMaterial3D.new()
var _layer := 0  ## Collision layer from the scene, restored on respawn.

@onready var mesh: MeshInstance3D = $Body
@onready var label: Label3D = $HealthLabel


func _ready() -> void:
	_layer = collision_layer
	health = max_health
	_home = global_position
	_flash_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_flash_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_flash_material.albedo_color = Color(1, 1, 1, 0.85)
	_update_label()


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= gravity * delta
	velocity.x = _knockback.x
	velocity.z = _knockback.z
	_knockback = _knockback.move_toward(Vector3.ZERO, knockback_friction * delta)
	move_and_slide()


func is_alive() -> bool:
	return health > 0


func take_hit(damage: int, knockback: Vector3, _poise := 0.0) -> void:
	if health <= 0:
		return
	health = maxi(health - damage, 0)
	_knockback = knockback
	if knockback.length() > 5.0:
		velocity.y = 3.0  # heavy hits pop the target slightly off the ground
	_update_label()
	_flash()
	_squash()
	if health == 0:
		_die()


func _flash() -> void:
	mesh.material_overlay = _flash_material
	await get_tree().create_timer(0.08).timeout
	mesh.material_overlay = null


func _squash() -> void:
	mesh.scale = Vector3(1.15, 0.85, 1.15)
	create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(mesh, "scale", Vector3.ONE, 0.18) \
		.set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)


func _die() -> void:
	label.text = "KO"
	collision_layer = 0
	await get_tree().create_timer(0.25).timeout
	var t := create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS)
	t.tween_property(mesh, "scale", Vector3(1.0, 0.05, 1.0), 0.3)
	await get_tree().create_timer(respawn_time).timeout
	global_position = _home
	reset_physics_interpolation()
	_knockback = Vector3.ZERO
	health = max_health
	collision_layer = _layer
	create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(mesh, "scale", Vector3.ONE, 0.25).set_trans(Tween.TRANS_BACK)
	_update_label()


func _update_label() -> void:
	label.text = "%d / %d" % [health, max_health]
