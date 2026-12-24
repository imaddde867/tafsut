extends GPUParticles3D
## Smoke that takes its colour from the hour. One scene serves a camp fire, a roof and the tall column over the stones.

@export_range(0.0, 1.0) var thickness := 0.45
@export var width := 1.0           ## Times the size of a camp fire's smoke.
@export var rise := 1.0            ## Times its speed; with lifetime this sets the height.
@export var wind := Vector3(0.10, 0.0, 0.05)
@export var fire_glow := 0.0       ## Orange light from below, at night only.
## Night air shows less smoke.
const NIGHT_THICKNESS := 0.55

var _material: ShaderMaterial


func _ready() -> void:
	var process := (process_material as ParticleProcessMaterial).duplicate() as ParticleProcessMaterial
	process.scale_min *= width
	process.scale_max *= width
	process.initial_velocity_min *= rise
	process.initial_velocity_max *= rise
	process.gravity = wind
	process_material = process
	_material = ((draw_pass_1 as QuadMesh).material as ShaderMaterial).duplicate()
	material_override = _material
	add_to_group("look_listener")
	set_hour(AirListener.hour_now(get_tree()))


func set_hour(hour: ValleyLook.Hour) -> void:
	var night := hour == ValleyLook.Hour.NIGHT
	AirListener.apply(_material, hour)
	_material.set_shader_parameter("thickness", thickness * (NIGHT_THICKNESS if night else 1.0))
	_material.set_shader_parameter("fire_glow", fire_glow if night else fire_glow * 0.25)
