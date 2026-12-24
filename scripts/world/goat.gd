class_name Goat
extends Node3D
## A goat: grazes, wanders near its home, trots off when someone comes too close, and can follow
## the hero home. Walks on the ground directly (no physics). AnimalRig puts the feet down; neck, ears,
## jaw and tail are moved here.

enum Mood { GRAZE, WALK, FLEE, FOLLOW, STAY }

@export var home_radius := 7.0
@export var shy := 2.6                ## Trots away when the hero is this close.
@export var size := 1.0

var mood := Mood.GRAZE
var home := Vector3.ZERO
var _goal := Vector3.ZERO
var _timer := 0.0
var _speed := 0.0
var _world: ValleyWorld
var _hero: Node3D
var _rig: AnimalRig
var _was := Vector3.ZERO
var _down := 0.0                      ## 0 head up, 1 nose in the grass.
var _look := Vector2.ZERO             ## Where the head is turned: to the side, up.
var _aim := Vector2.ZERO
var _glance := 0.0                    ## Counts down to the next look around.
var _up := 0.0                        ## Still looking around for this long.
var _ear := Vector2.ZERO
var _tail := 0.0
var _clock := 0.0
var _wait := 0.0
var _chance := RandomNumberGenerator.new()   ## Own dice, for small movements only.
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
	_rig = AnimalRig.new(self, _model)
	if _world:
		_rig.ground = _world.height
	_was = global_position
	_clock = _chance.randf() * 20.0
	_glance = _chance.randf_range(2.0, 7.0)
	for m: Node in _model.find_children("Hair*", "GeometryInstance3D", true, false):
		(m as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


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
	_wait += delta
	if _far_away() and _wait < 0.08:      # nobody can see single frames from there
		return
	_move_body(_wait)
	_wait = 0.0


func _far_away() -> bool:
	var camera := get_viewport().get_camera_3d()
	return camera != null and camera.global_position.distance_squared_to(global_position) > 45.0 * 45.0


func _move_body(delta: float) -> void:
	_clock += delta
	_rig.step(delta, (global_position - _was) / delta)
	_was = global_position
	var hero_near := _hero != null and _hero.global_position.distance_to(global_position) < 9.0
	# Eating, with a look around now and then, sooner when someone is near.
	_glance -= delta * (1.8 if hero_near else 1.0)
	_up -= delta
	if _glance < 0.0:
		_glance = _chance.randf_range(5.0, 12.0)
		_up = _chance.randf_range(1.6, 3.4)
		_aim = Vector2(_chance.randf_range(-0.9, 0.9), _chance.randf_range(-0.1, 0.2))
	var eating := mood == Mood.GRAZE and _speed < 0.1 and _up < 0.0
	_down = move_toward(_down, 1.0 if eating else 0.0, delta * (0.9 if eating else 1.6))
	var down := smoothstep(0.0, 1.0, _down)
	var aim := Vector2.ZERO
	if _speed < 0.3 and not eating:
		aim = _aim
		if hero_near:
			var to := to_local(_hero.global_position + Vector3.UP * 1.4) - Vector3(0, 0.85, -0.5)
			var side := atan2(-to.x, -to.z)
			if absf(side) < 1.9:
				aim = Vector2(clampf(side, -1.25, 1.25), clampf(atan2(to.y, Vector2(to.x, to.z).length()), -0.3, 0.5))
	_look = _look.lerp(aim, 1.0 - exp(-4.0 * delta))
	var run := clampf(_speed / 3.4, 0.0, 1.0)
	var nod := sin(_rig.phase * TAU * 2.0) * minf(_speed, 1.0) * 0.045
	var tug := sin(_clock * 2.3) * 0.05 + maxf(sin(_clock * 5.1), 0.0) * 0.05
	_rig.down = down
	_rig.bend("Neck", -1.06 * down - 0.22 * run + nod - tug * down * 0.5 + _look.y * 0.3, _look.x * 0.4 + 0.18 * sin(_clock * 0.37) * down)
	_rig.bend("Neck2", -0.86 * down + 0.05 * run + _look.y * 0.3, _look.x * 0.35)
	_rig.bend("Head", 0.92 * down + 0.16 * run - nod * 0.8 + tug * down + _look.y * 0.5, _look.x * 0.45, _look.x * -0.1)
	# Chewing: a goat's jaw goes round, not only up and down.
	var chew := (0.4 + 0.6 * float(sin(_clock * 0.6) > -0.3)) * (1.0 - run)
	_rig.bend("Jaw", -(0.5 + 0.5 * sin(_clock * 9.0)) * 0.10 * chew, sin(_clock * 9.0 + 1.2) * 0.05 * chew)
	# Ears turn on their own and flick at flies; laid back when running.
	if _chance.randf() < delta * 0.5:
		_ear[_chance.randi() % 2] = 1.0
	_ear = _ear.move_toward(Vector2.ZERO, delta * 2.2)
	for i in 2:
		var s := 1.0 if i == 0 else -1.0
		var flick := sin(_ear[i] * TAU * 2.0) * _ear[i] * 0.5
		_rig.bend("EarL" if i == 0 else "EarR", 0.1 * sin(_clock * 0.7 + i * 2.0), s * (0.55 * run + 0.18 * sin(_clock * 0.43 + i)), s * (flick + nod * 1.5 + 0.12 * down))
	if _chance.randf() < delta * 0.25:
		_tail = 1.0
	_tail = maxf(_tail - delta * 0.8, 0.0)
	var wag := sin(_clock * 24.0) * 0.5 * minf(_tail * 3.0, 1.0)
	_rig.bend("Tail", -0.35 * run, wag)
	_rig.bend("Tail2", 0.0, wag * 0.8)
	_rig.bend("Chest", 0.0, _look.x * 0.06)
	_rig.apply()
