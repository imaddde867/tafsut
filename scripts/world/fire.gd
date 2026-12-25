class_name CampFire
extends Node3D
## A camp fire: simulated flames, coals, sparks and moving light. Smaller and quieter by day, full at night.

@export var burning := true: set = set_burning
@export var night_light := 7.0           ## Energy of the light at night.
@export var day_light := 2.0
@export var night_range := 15.0
@export var sparks_at_night := 1.0       ## Share of the sparks that fly.

var _night := false
var _stones: Array[StandardMaterial3D] = []

@onready var _flames: Array[MeshInstance3D] = [$Flames/Front, $Flames/Back, $Flames/Low]
@onready var _light := $Light as OmniLight3D
@onready var _sparks := $Sparks as GPUParticles3D
@onready var _coals := $Bed/Coals as MeshInstance3D


func _ready() -> void:
	add_to_group("look_listener")
	for flame in _flames:
		flame.set_instance_shader_parameter("start", randf())
	set_hour(AirListener.hour_now(get_tree()))
	set_burning(burning)


func set_burning(on: bool) -> void:
	burning = on
	if not is_node_ready():
		return
	$Flames.visible = on
	_light.visible = on
	_sparks.emitting = on
	_coals.visible = on
	_soot()


func set_hour(hour: ValleyLook.Hour) -> void:
	var night := hour == ValleyLook.Hour.NIGHT
	_light.base = night_light if night else day_light
	_light.omni_range = night_range if night else 6.0
	_night = night
	_soot()
	_sparks.amount_ratio = sparks_at_night if night else 0.45
	var material := _flames[0].material_override as ShaderMaterial    # all fires share it
	material.set_shader_parameter("strength", [1.6, 1.25, 1.2][hour])
	material.set_shader_parameter("solid", [0.85, 0.80, 0.65][hour])
	material.set_shader_parameter("haze_distance", ValleyLook.HOURS[hour].haze_distance)


## The stones of the hearth sit right at the light: sooty, so that they don't burn out to white.
func _soot() -> void:
	if _stones.is_empty():
		for node in $Ring.find_children("*", "MeshInstance3D", true, false):
			var mesh := node as MeshInstance3D
			for i in mesh.mesh.get_surface_count():
				var stone := mesh.mesh.surface_get_material(i).duplicate() as StandardMaterial3D
				mesh.set_surface_override_material(i, stone)
				_stones.append(stone)
	for stone in _stones:
		stone.albedo_color = Color(0.22, 0.21, 0.20) if burning and _night else Color.WHITE


## Shadows from firelight cost the most, so only the best quality has them.
func set_quality(quality: ValleyLook.Quality) -> void:
	_light.shadow_enabled = quality == ValleyLook.Quality.HIGH
