extends Interactable
## A person of the valley. Breathes, turns toward you when you are close, and can rock back and
## forth over a grinding stone.

@export var turns_to_hero := true
@export var grinding := false

var _t := randf() * 10.0
var _rest_yaw := 0.0
var _hero: Node3D
@onready var _model: Node3D = $Model
@onready var _torso := $Model.find_child("Torso") as Node3D
@onready var _rubber := get_node_or_null("Quern/Rubber") as Node3D


func _ready() -> void:
	super()
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	_rest_yaw = _model.rotation.y
	_hero = get_tree().get_first_node_in_group("player") as Node3D


func _process(delta: float) -> void:
	_t += delta
	if grinding and _torso:
		var push := sin(_t * 2.6)
		_torso.rotation.x = -0.32 + push * 0.13
		if _rubber:
			_rubber.position.z = 0.02 - push * 0.13
	else:
		_model.scale.y = 1.0 + 0.008 * sin(_t * 1.7)
	if turns_to_hero and _hero:
		var to := _hero.global_position - global_position
		var yaw := _rest_yaw
		if Vector2(to.x, to.z).length() < reach + 2.0:
			yaw = atan2(-to.x, -to.z) - global_rotation.y
		_model.rotation.y = lerp_angle(_model.rotation.y, yaw, 1.0 - exp(-3.0 * delta))
