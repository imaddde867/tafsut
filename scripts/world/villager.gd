extends Interactable
## A person of the valley. Looks up when you come close, then turns toward you, and can rock back and
## forth over a grinding stone. The small movements of the body live in the model (person.gd).

@export var turns_to_hero := true
@export var grinding := false

const TURN_FROM := 0.5                 ## Only looks, without turning, while you are this near the front (radians).
const TURN_SPEED := 2.2                ## Radians per second at most.

var _t := randf() * 10.0
var _rest_yaw := 0.0
var _hero: Node3D
var _close := 0.0                      ## How long the hero has been near.
var _turning := false
var _stone := Vector3.ZERO
var _alive := false                    ## The model moves by itself.
var _seated := false
@onready var _model: Node3D = $Model
@onready var _torso := $Model.find_child("Torso") as Node3D
@onready var _rubber := get_node_or_null("Quern/Rubber") as Node3D


func _ready() -> void:
	super()
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	_rest_yaw = _model.rotation.y
	_hero = get_tree().get_first_node_in_group("player") as Node3D
	_alive = "push" in _model
	# Whoever sits or kneels stays there and only turns the head.
	_seated = _alive and _model.get("style") in [1, 2, 3]
	if _rubber:
		_stone = _rubber.position


func _process(delta: float) -> void:
	_t += delta
	if _alive:
		if grinding and _rubber:
			var push: float = _model.get("push")
			_rubber.position = _stone + Vector3(0.0, 0.004 * push, -0.13 * push)
	elif grinding and _torso:
		var push := sin(_t * 2.6)
		_torso.rotation.x = -0.32 + push * 0.13
		if _rubber:
			_rubber.position.z = 0.02 - push * 0.13
	else:
		_model.scale.y = 1.0 + 0.008 * sin(_t * 1.7)
	if turns_to_hero and _hero and not _seated:
		_turn(delta)


## The head goes first (person.gd); the feet follow only when the neck would have to strain.
func _turn(delta: float) -> void:
	var to := _hero.global_position - global_position
	var yaw := _rest_yaw
	var near := Vector2(to.x, to.z).length() < reach + 2.0
	_close = _close + delta if near else 0.0
	if near:
		yaw = atan2(-to.x, -to.z) - global_rotation.y
	var off := wrapf(yaw - _model.rotation.y, -PI, PI)
	if absf(off) > (TURN_FROM if near else 0.02) and (_close > 0.45 or not near):
		_turning = true
	elif absf(off) < 0.06:
		_turning = false
	if near and _close <= 0.45:
		_turning = false
	var step := 0.0
	if _turning:
		step = clampf(off * (1.0 - exp(-3.0 * delta)), -TURN_SPEED * delta, TURN_SPEED * delta)
	_model.rotation.y += step
	if _alive:
		_model.set("turning", step / maxf(delta, 0.0001))
