extends OmniLight3D
## Firelight that is never quite still.

var _t := randf() * 10.0
@onready var _base := light_energy


func _process(delta: float) -> void:
	_t += delta
	light_energy = _base * (1.0 + 0.14 * sin(_t * 9.0) + 0.1 * sin(_t * 23.0))
