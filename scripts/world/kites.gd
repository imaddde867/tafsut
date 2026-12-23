extends Node3D
## Black kites circling on the warm air. Seen from the village, they mark the standing stones.

const KITE := preload("res://assets/models/first_valley/kite.glb")

@export var count := 5
@export var radius := 15.0
@export var height := 17.0

var _birds: Array[Node3D] = []
var _t := 0.0


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	for i in count:
		var b := KITE.instantiate() as Node3D
		b.scale = Vector3.ONE * 1.5
		add_child(b)
		_birds.append(b)


func _process(delta: float) -> void:
	_t += delta
	for i in _birds.size():
		var b := _birds[i]
		var a := _t * (0.3 + 0.03 * i) + i * 2.1
		var r := radius * (0.6 + 0.2 * (i % 3)) + 2.0 * sin(_t * 0.2 + i)
		b.position = Vector3(cos(a) * r, height + i * 1.8 + 1.5 * sin(_t * 0.3 + i * 1.7), sin(a) * r)
		b.rotation = Vector3(0, -a + PI, -0.4)
		var beat := maxf(sin(_t * 0.5 + i * 2.0) - 0.5, 0.0) * 2.0
		var flap := 0.12 + sin(_t * 9.0 + i) * 0.45 * beat
		(b.find_child("WingL") as Node3D).rotation.z = -flap
		(b.find_child("WingR") as Node3D).rotation.z = flap
