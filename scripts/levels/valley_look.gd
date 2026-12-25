class_name ValleyLook
extends Node3D
## The light and the air of the approved pictures (docs/visual_identity.md): sun or moon, sky, haze,
## colors, and the three quality levels. The land stays the same, only this changes with the hour.
##
## Everything that depends on quality or hour asks here: join the group "look_listener" and offer
## set_quality(quality) and/or set_hour(hour).

enum Hour {DAY, LATE_AFTERNOON, NIGHT}
enum Quality {LOW, MEDIUM, HIGH}

const SKIES := "res://assets/textures/look/"
const SHADERS := "res://assets/shaders/look/"
## Where the light stands: degrees clockwise from north, and above the ground. Colors are linear.
const HOURS := {
	Hour.DAY: {
		"sky": "sky_day.hdr", "sun_in_picture": 0.5947, "sky_light": 1.25, "sky_colors": 1.08, "sky_tint": Vector3.ONE,
		"sky_max": 3.0, "turn": -62.0, "height": 43.0, "color": Color(1.0, 0.93, 0.80), "energy": 4.6 / PI,
		"haze": Vector3(0.42, 0.56, 0.76), "haze_to_sun": Vector3(0.60, 0.68, 0.76), "haze_distance": 620.0,
		"haze_height": 90.0, "haze_strength": 0.85, "haze_top": 0.12, "from_ground": Vector3(0.20, 0.16, 0.09),
		"disc": 0.0, "exposure": 0.95, "contrast": 1.10, "saturation": 1.14, "shafts": 0.0004,
	},
	Hour.LATE_AFTERNOON: {
		"sky": "sky_late_afternoon.hdr", "sun_in_picture": 0.5996, "sky_light": 0.42, "sky_colors": 0.9, "sky_tint": Vector3.ONE,
		"sky_max": 3.0, "turn": 21.0, "height": 8.5, "color": Color(1.0, 0.56, 0.24), "energy": 5.6 / PI,
		"haze": Vector3(0.60, 0.37, 0.21), "haze_to_sun": Vector3(1.15, 0.62, 0.27), "haze_distance": 150.0,
		"haze_height": 26.0, "haze_strength": 0.93, "haze_top": 0.42, "from_ground": Vector3(0.14, 0.085, 0.035),
		"disc": 1.0, "exposure": 1.2, "contrast": 1.14, "saturation": 1.14, "shafts": 0.0015,
	},
	Hour.NIGHT: {
		"sky": "sky_night.hdr", "sun_in_picture": 0.55, "sky_light": 0.34, "sky_colors": 0.6, "sky_tint": Vector3(0.42, 0.68, 1.25),
		"sky_max": 1.2, "turn": -40.0, "height": 36.0, "color": Color(0.42, 0.60, 1.0), "energy": 0.75 / PI,
		"haze": Vector3(0.030, 0.058, 0.105), "haze_to_sun": Vector3(0.036, 0.066, 0.115), "haze_distance": 70.0,
		"haze_height": 16.0, "haze_strength": 0.94, "haze_top": 0.30, "from_ground": Vector3(0.010, 0.014, 0.022),
		"disc": 0.0, "exposure": 2.1, "contrast": 1.10, "saturation": 1.12, "shafts": 0.0003,
	},
}

@export var hour := Hour.LATE_AFTERNOON
@export var quality := Quality.HIGH

var sun := DirectionalLight3D.new()
var environment := Environment.new()
var _sky := ShaderMaterial.new()
var _haze := ShaderMaterial.new()
var _blown := 0.0


func _ready() -> void:
	add_to_group("valley_look")
	_build()
	set_hour(hour)
	PlayerSettings.read()
	set_quality(PlayerSettings.quality)


## Gusts travel over the whole valley at once: grass, trees and the sound of the wind follow this.
func _process(delta: float) -> void:
	_blown += delta
	RenderingServer.global_shader_parameter_set("wind_gust", Vector4(0.97, -0.24, 1.0, _blown))
	for who: Array in [["player", "walker", 1.0], ["enemy", "walker_2", 2.6]]:
		var node := get_tree().get_first_node_in_group(who[0]) as Node3D
		if node:
			var p := node.global_position
			RenderingServer.global_shader_parameter_set(who[1], Vector4(p.x, p.y, p.z, who[2]))


func toward_sun() -> Vector3:
	return sun.global_basis.z


func set_hour(new_hour: Hour) -> void:
	hour = new_hour
	var h: Dictionary = HOURS[hour]
	var turn := deg_to_rad(h.turn)
	var height := deg_to_rad(h.height)
	var toward := Vector3(sin(turn) * cos(height), sin(height), -cos(turn) * cos(height))
	sun.look_at_from_position(Vector3.ZERO, -toward)
	sun.light_color = (h.color as Color).linear_to_srgb()
	sun.light_energy = h.energy
	for material: ShaderMaterial in [_sky, _haze]:
		material.set_shader_parameter("sun_direction", toward)
		material.set_shader_parameter("haze_color", h.haze)
		material.set_shader_parameter("sun_haze_color", h.haze_to_sun)
	_sky.set_shader_parameter("panorama", load(SKIES + h.sky))
	_sky.set_shader_parameter("sun_in_picture", h.sun_in_picture)
	_sky.set_shader_parameter("brightness", h.sky_light)
	_sky.set_shader_parameter("saturation", h.sky_colors)
	_sky.set_shader_parameter("tint", h.sky_tint)
	_sky.set_shader_parameter("brightest", h.sky_max)
	_sky.set_shader_parameter("disc", h.disc)
	_sky.set_shader_parameter("lift", 0.42 if hour == Hour.NIGHT else 0.0)
	_sky.set_shader_parameter("stars", 1.3 if hour == Hour.NIGHT else 0.0)
	_sky.set_shader_parameter("haze_strength", h.haze_strength)
	_sky.set_shader_parameter("haze_top", h.haze_top)
	_sky.set_shader_parameter("ground_color", h.from_ground)
	_haze.set_shader_parameter("distance_scale", h.haze_distance)
	_haze.set_shader_parameter("height_scale", h.haze_height)
	_haze.set_shader_parameter("strength", h.haze_strength)
	environment.tonemap_exposure = h.exposure
	environment.adjustment_contrast = h.contrast
	environment.adjustment_saturation = h.saturation
	environment.volumetric_fog_density = h.shafts
	get_tree().call_group("look_listener", "set_hour", hour)


func set_quality(new_quality: Quality) -> void:
	quality = new_quality
	var low := quality == Quality.LOW
	var view := get_viewport()
	# Each picture is put together from the last few (FSR 2). Without that, thin grass and leaves shimmer.
	view.msaa_3d = Viewport.MSAA_DISABLED
	view.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2
	view.scaling_3d_scale = [0.59, 0.77, 1.0][quality]
	view.fsr_sharpness = 0.6
	RenderingServer.directional_shadow_atlas_set_size([2048, 4096, 8192][quality], true)
	sun.directional_shadow_max_distance = [80.0, 120.0, 170.0][quality]
	environment.ssao_enabled = not low
	environment.ssil_enabled = quality == Quality.HIGH
	environment.volumetric_fog_enabled = not low
	get_tree().call_group("look_listener", "set_quality", quality)


func _build() -> void:
	sun.name = "Sun"
	sun.light_angular_distance = 0.0
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_split_1 = 0.06
	sun.directional_shadow_split_2 = 0.16
	sun.directional_shadow_split_3 = 0.42
	sun.directional_shadow_blend_splits = true
	sun.shadow_normal_bias = 1.2
	sun.light_volumetric_fog_energy = 0.4
	add_child(sun)

	_sky.shader = load(SHADERS + "sky.gdshader")
	var sky := Sky.new()
	sky.sky_material = _sky
	sky.process_mode = Sky.PROCESS_MODE_QUALITY
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	environment.adjustment_enabled = true
	environment.adjustment_brightness = 1.05
	environment.ssao_radius = 1.2
	environment.ssao_intensity = 2.0
	environment.ssil_radius = 4.0
	environment.glow_enabled = true
	environment.glow_intensity = 0.5
	environment.glow_bloom = 0.04
	environment.glow_hdr_threshold = 1.2
	environment.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	# Thin mist only for shafts of light; the haze itself is haze.gdshader.
	environment.volumetric_fog_albedo = Color(1.0, 0.85, 0.7)
	environment.volumetric_fog_anisotropy = 0.75
	environment.volumetric_fog_length = 90.0
	environment.volumetric_fog_ambient_inject = 0.0
	environment.volumetric_fog_sky_affect = 0.0
	var world := WorldEnvironment.new()
	world.environment = environment
	add_child(world)

	_haze.shader = load(SHADERS + "haze.gdshader")
	var haze := MeshInstance3D.new()
	haze.name = "Haze"
	_haze.render_priority = -5   # after the stream, before smoke and flames
	haze.mesh = QuadMesh.new()
	haze.material_override = _haze
	haze.custom_aabb = AABB(Vector3.ONE * -5000.0, Vector3.ONE * 10000.0)
	haze.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(haze)

	var layer := CanvasLayer.new()
	layer.layer = 0
	var lens := ColorRect.new()
	var lens_material := ShaderMaterial.new()
	lens_material.shader = load(SHADERS + "lens.gdshader")
	lens.material = lens_material
	lens.set_anchors_preset(Control.PRESET_FULL_RECT)
	lens.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(lens)
	add_child(layer)
