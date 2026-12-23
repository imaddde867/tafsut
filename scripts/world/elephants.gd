extends Node3D
## A small herd crossing the plain under the lookout, out of reach. A long slow walk back and forth.

const ELEPHANT := preload("res://assets/models/first_valley/elephant.glb")

@export var walk := Vector3(0, 0, 44)  ## From this node to the far end of their walk.
@export var speed := 0.75
@export var sizes: Array[float] = [1.0, 0.86, 0.5, 0.94]

var _herd: Array[Node3D] = []
var _t := 0.0
var _world: ValleyWorld


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	_world = get_tree().get_first_node_in_group("valley_world") as ValleyWorld
	for s in sizes:
		var e := ELEPHANT.instantiate() as Node3D
		e.scale = Vector3.ONE * s
		add_child(e)
		_herd.append(e)


func _process(delta: float) -> void:
	_t += delta
	var length := walk.length()
	var dir := walk / length
	var side := dir.cross(Vector3.UP)
	for i in _herd.size():
		var e := _herd[i]
		var s := fposmod(_t * speed - i * 5.0 + 12.0, length * 2.0)
		var back := s > length
		var turn := smoothstep(0.0, 4.0, s) if not back else smoothstep(length, length + 4.0, s)
		var along := (length * 2.0 - s) if back else s
		var spread := sin(i * 2.4) * 3.0 + sin(along * 0.12 + i) * 1.2
		var p := global_position + dir * along + side * spread
		p.y = _world.height(p.x, p.z) if _world else p.y
		e.global_position = p
		var heading := atan2(-dir.x, -dir.z)
		e.rotation.y = heading + PI * (turn if back else 1.0 + turn)
		var step := _t * speed * 2.4 / sizes[i] + i
		for k in 4:
			var leg := e.find_child(["LegFL", "LegBR", "LegFR", "LegBL"][k]) as Node3D
			leg.rotation.x = sin(step + [0.0, 0.6, PI, PI + 0.6][k]) * 0.26
		(e.find_child("Head") as Node3D).rotation = Vector3(0.06 * sin(step * 0.5), 0.12 * sin(_t * 0.3 + i), 0)
