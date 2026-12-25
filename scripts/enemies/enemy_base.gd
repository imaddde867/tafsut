class_name EnemyBase
extends Combatant
## Shared enemy plumbing: gravity, knockback, hit flash, squash, health label, death and respawn.
## Subclasses implement _think() (their brain) and extend take_hit().
##
## Scene layout every enemy follows (so models and animations can be swapped in later):
##   Root (CharacterBody3D)
##     Pivot (Node3D)        yaw only: where the enemy faces. Hit/attack boxes live here.
##       Visual (Node3D)     purely visual: tilt, squash, death flatten. Never holds collision.
##         Mesh ...          the model (later: imported character + AnimationPlayer)
##     Collision, HealthLabel

@export var size := 1.0                 ## Everything visible is this many times its modelled size.
@export var knockback_friction := 14.0  ## How fast knockback slides to a stop (m/s per s).
@export var respawns := true            ## Off = stays dead (story fights).
@export var respawn_time := 3.0
@export var show_numbers := true        ## Health in numbers over the head (training). Off = a health bar, nothing once dead.
@export var gravity := 25.0
@export var kill_height := -20.0        ## Falling below this teleports it home (safety net).
@export var squash_amount := 0.12       ## How much the body squashes when hit.

var _knockback := Vector3.ZERO
var _home := Vector3.ZERO
var _home_turn := 0.0
var _layer := 0                 ## Collision layer from the scene, restored on respawn.
var _flash_t := 0.0
var _flash_material := StandardMaterial3D.new()
var _death_t := -1.0            ## >= 0 while dead: seconds since death.
var _flattened := false

@onready var pivot: Node3D = $Pivot
@onready var visual: Node3D = $Pivot/Visual
@onready var mesh: MeshInstance3D = $Pivot/Visual/Mesh
@onready var label: Label3D = $HealthLabel


func _ready() -> void:
	super()
	_layer = collision_layer
	label.visible = show_numbers
	pivot.scale = Vector3.ONE * size
	_home = global_position
	_home_turn = pivot.rotation.y
	_flash_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_flash_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_flash_material.albedo_color = Color(1, 1, 1, 0.85)
	_update_label()


func _physics_process(delta: float) -> void:
	if global_position.y < kill_height:
		global_position = _home
		reset_physics_interpolation()
		velocity = Vector3.ZERO
	if not is_on_floor():
		velocity.y -= gravity * delta
	_tick_flash(delta)
	_tick_death(delta)
	var move := _think(delta)
	velocity.x = move.x + _knockback.x
	velocity.z = move.z + _knockback.z
	_knockback = _knockback.move_toward(Vector3.ZERO, knockback_friction * delta)
	move_and_slide()


## The brain: return the desired horizontal movement velocity for this tick.
func _think(_delta: float) -> Vector3:
	return Vector3.ZERO


func is_dead() -> bool:
	return _death_t >= 0.0


# --- Feedback -----------------------------------------------------------------------------

func _flash() -> void:
	mesh.material_overlay = _flash_material
	_flash_t = 0.08


func _tick_flash(delta: float) -> void:
	if _flash_t > 0.0:
		_flash_t -= delta
		if _flash_t <= 0.0:
			mesh.material_overlay = null


func _squash() -> void:
	visual.scale = Vector3(1.0 + squash_amount, 1.0 - squash_amount, 1.0 + squash_amount)
	create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(visual, "scale", Vector3.ONE, 0.18) \
		.set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)


func _update_label() -> void:
	label.text = "%d / %d" % [health, max_health]


# --- Death and respawn --------------------------------------------------------------------

func _die() -> void:
	health = 0
	label.text = "KO"
	collision_layer = 0
	_death_t = 0.0
	_flattened = false
	_on_died()


func _tick_death(delta: float) -> void:
	if _death_t < 0.0:
		return
	if not respawns and _death_t > 0.25 + respawn_time:
		return
	_death_t += delta
	if not _flattened and _death_t >= 0.25:
		_flattened = true
		create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(visual, "scale", Vector3(1.0, 0.05, 1.0), 0.3)
	if respawns and _death_t >= 0.25 + respawn_time:
		_respawn()


## Back home at full health, as if the fight never happened (used when the hero falls).
func reset_fight() -> void:
	_respawn()


func _respawn() -> void:
	_death_t = -1.0
	global_position = _home
	pivot.rotation.y = _home_turn
	reset_physics_interpolation()
	_knockback = Vector3.ZERO
	health = max_health
	collision_layer = _layer
	visual.rotation.x = 0.0
	create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(visual, "scale", Vector3.ONE, 0.25).set_trans(Tween.TRANS_BACK)
	_update_label()
	health_changed.emit(health, max_health)
	_on_respawned()


## Hooks for subclasses.
func _on_died() -> void:
	pass


func _on_respawned() -> void:
	pass
