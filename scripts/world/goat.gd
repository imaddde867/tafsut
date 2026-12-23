class_name Goat
extends Node3D
## A goat: grazes, wanders near its home, trots off when someone comes too close, and can follow
## the hero home. Walks on the ground directly (no physics), so a herd costs almost nothing.

enum Mood { GRAZE, WALK, FLEE, FOLLOW, STAY }

@export var home_radius := 7.0
@export var shy := 2.6                ## Trots away when the hero is this close.
@export var size := 1.0

var mood := Mood.GRAZE
var home := Vector3.ZERO
var _goal := Vector3.ZERO
var _timer := 0.0
var _speed := 0.0
var _stride := 0.0
var _neck := 0.0
var _world: ValleyWorld
var _hero: Node3D
var _legs: Array[Node3D] = []
@onready var _model: Node3D = $Model


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	scale = Vector3.ONE * size
	home = global_position
	_goal = home
	_timer = randf_range(1.0, 5.0)
	rotation.y = randf() * TAU
	_world = get_tree().get_first_node_in_group("valley_world") as ValleyWorld
	_hero = get_tree().get_first_node_in_group("player") as Node3D
	for n: String in ["LegFL", "LegBR", "LegFR", "LegBL"]:  # diagonal pairs step together
		_legs.append(_model.find_child(n) as Node3D)


func follow_hero() -> void:
	mood = Mood.FOLLOW


func settle(at: Vector3) -> void:
	home = at
	_goal = at
	mood = Mood.WALK


func _process(delta: float) -> void:
	_timer -= delta
	var to_hero := _hero.global_position - global_position if _hero else Vector3(99, 0, 0)
	to_hero.y = 0.0
	var top := 0.0
	match mood:
		Mood.GRAZE:
			if to_hero.length() < shy:
				_goal = global_position - to_hero.normalized().rotated(Vector3.UP, randf_range(-0.6, 0.6)) * 5.0
				mood = Mood.FLEE
			elif _timer <= 0.0:
				_goal = home + Vector3(randf_range(-1, 1), 0, randf_range(-1, 1)) * home_radius
				mood = Mood.WALK
		Mood.WALK:
			top = 0.8
		Mood.FLEE:
			top = 3.4
		Mood.FOLLOW:
			_goal = _hero.global_position
			top = 5.4 if to_hero.length() > 5.0 else 3.6
			if to_hero.length() < 2.4:
				top = 0.0
		Mood.STAY:
			pass
	var to := _goal - global_position
	to.y = 0.0
	if top > 0.0 and to.length() < 0.4:
		mood = Mood.GRAZE
		_timer = randf_range(3.0, 9.0)
		top = 0.0
	_speed = move_toward(_speed, top, delta * 6.0)
	if _speed > 0.05 and to.length() > 0.1:
		rotation.y = lerp_angle(rotation.y, atan2(-to.x, -to.z), 1.0 - exp(-6.0 * delta))
		global_position += -global_basis.z.normalized() * _speed * delta
	if _world:
		global_position.y = _world.height(global_position.x, global_position.z)
	_stride += _speed * delta * 5.5
	var swing := clampf(_speed * 0.3, 0.0, 0.7)
	for i in 4:
		_legs[i].rotation.x = sin(_stride + (0.0 if i < 2 else PI)) * swing
	_model.position.y = absf(sin(_stride)) * 0.05 * swing
	var down := 1.0 if mood == Mood.GRAZE and _speed < 0.1 else 0.0
	_neck = lerpf(_neck, down, 1.0 - exp(-3.0 * delta))
	(_model.find_child("Neck") as Node3D).rotation.x = -_neck * (1.35 + 0.08 * sin(_timer * 5.0))
