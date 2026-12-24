extends Node3D
## Butterflies between flowers: a tumbling flight, then a rest with the wings slowly opening and closing.
## Large whites and red admirals, life size. By day and in the late afternoon only.

const KINDS: Array[PackedScene] = [preload("res://assets/models/valley/animals/butterfly_white.glb"), preload("res://assets/models/valley/animals/butterfly_admiral.glb")]

@export var count := 6
@export var radius := 4.0
@export var flowers := 0.35              ## Height above the ground where they rest.
@export var seen_from := 25.0

class Fly:
	var node: Node3D
	var left: Node3D
	var right: Node3D
	var goal := Vector3.ZERO
	var speed := Vector3.ZERO
	var rest := 0.0
	var beat := 0.0
	var turn := 0.0

var _flies: Array[Fly] = []
var _world: ValleyWorld


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	_world = get_tree().get_first_node_in_group("valley_world") as ValleyWorld
	for i in count:
		var f := Fly.new()
		f.node = KINDS[0 if i % 3 < 2 else 1].instantiate() as Node3D
		add_child(f.node)
		f.left = f.node.find_child("WingL") as Node3D
		f.right = f.node.find_child("WingR") as Node3D
		for m: Node in f.node.find_children("*", "GeometryInstance3D", true, false):
			(m as GeometryInstance3D).visibility_range_end = seen_from
		f.goal = _flower()
		f.node.global_position = f.goal
		f.rest = randf() * 4.0
		f.beat = randf() * TAU
		_flies.append(f)


func _flower() -> Vector3:
	var a := randf() * TAU
	var p := global_position + Vector3(cos(a), 0, sin(a)) * radius * sqrt(randf())
	p.y = (_world.height(p.x, p.z) if _world else global_position.y) + flowers * randf_range(0.7, 1.3)
	return p


func _process(delta: float) -> void:
	var camera := get_viewport().get_camera_3d()
	if camera and camera.global_position.distance_to(global_position) > seen_from + radius:
		return
	for f in _flies:
		var open: float
		if f.rest > 0.0:
			f.rest -= delta
			f.beat += delta * 1.6
			open = 0.75 + 0.62 * sin(f.beat)
			if f.rest <= 0.0:
				f.goal = _flower()
		else:
			var to := f.goal - f.node.global_position
			f.beat += delta * 62.0
			open = 0.25 + 1.0 * sin(f.beat)
			# Every stroke throws them a little off their way.
			var dodge := Vector3(sin(f.beat * 0.13), 1.1 * sin(f.beat * 0.21) + 0.5, cos(f.beat * 0.17)) * 1.3 * clampf(to.length(), 0.15, 1.0)
			f.speed = f.speed.lerp(to.normalized() * 1.1 + dodge, 1.0 - exp(-5.0 * delta))
			f.node.global_position += f.speed * delta
			f.turn = lerp_angle(f.turn, atan2(-f.speed.x, -f.speed.z), 1.0 - exp(-7.0 * delta))
			if to.length() < 0.06:
				f.rest = randf_range(1.5, 6.0)
		f.node.rotation = Vector3(0.25, f.turn, 0.0)
		f.left.rotation.z = -open
		f.right.rotation.z = open
