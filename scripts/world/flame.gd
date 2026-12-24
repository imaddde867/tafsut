extends OmniLight3D
## Firelight that is never quite still: it breathes, trembles and shifts a little, so shadows move.

var _t := randf() * 100.0
var _noise := FastNoiseLite.new()
@onready var base := light_energy
@onready var _at := position


func _ready() -> void:
	shadow_caster_mask = ~ValleyWorld.GRASS_SHADOW_LAYER
	_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX
	_noise.frequency = 1.0
	_noise.fractal_octaves = 2


func _process(delta: float) -> void:
	_t += delta
	var slow := _noise.get_noise_2d(_t * 1.6, 0.0)
	var fast := _noise.get_noise_2d(_t * 7.0, 20.0)
	light_energy = base * (1.0 + 0.18 * slow + 0.09 * fast)
	position = _at + Vector3(_noise.get_noise_2d(_t * 3.0, 40.0), 0.6 * fast, _noise.get_noise_2d(_t * 3.0, 60.0)) * 0.03
