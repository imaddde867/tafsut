class_name AirListener
extends RefCounted
## Passes the hour's light and haze on to a shader, so fire and smoke sit in the same air as the land.


static func apply(material: ShaderMaterial, hour: ValleyLook.Hour) -> void:
	var h: Dictionary = ValleyLook.HOURS[hour]
	var turn := deg_to_rad(h.turn)
	var height := deg_to_rad(h.height)
	var color: Color = h.color * (h.energy as float)
	material.set_shader_parameter("sun_direction", Vector3(sin(turn) * cos(height), sin(height), -cos(turn) * cos(height)))
	material.set_shader_parameter("sun_color", Vector3(color.r, color.g, color.b))
	material.set_shader_parameter("haze_color", h.haze)
	material.set_shader_parameter("sun_haze_color", h.haze_to_sun)
	material.set_shader_parameter("haze_distance", h.haze_distance)
	material.set_shader_parameter("haze_strength", h.haze_strength)


## The hour that is showing now, for things that join after the light was set.
static func hour_now(tree: SceneTree) -> ValleyLook.Hour:
	var look := tree.get_first_node_in_group("valley_look") as ValleyLook
	return look.hour if look else ValleyLook.Hour.LATE_AFTERNOON
