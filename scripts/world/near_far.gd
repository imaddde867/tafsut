@tool
class_name NearFar
extends Node3D
## A building or fence in two versions: the full one close by, a light one further off. Each copy can have
## its own tint, so two built from the same model do not look alike. Houses also glow faintly inside at night.

@export var tint := Color.WHITE: set = set_tint
@export var near_until := 34.0       ## Meters. Beyond this the light version is drawn.
@export var ember_at := Vector3(0.0, 0.45, -0.1)
@export var ember_light := 0.0       ## Energy of the glow of the hearth indoors, at night.

var _ember: OmniLight3D


func _ready() -> void:
	for mesh: MeshInstance3D in $Near.find_children("*", "MeshInstance3D", true, false):
		mesh.visibility_range_end = near_until
		mesh.visibility_range_end_margin = 1.5
	var far := get_node_or_null("Far")
	if far:
		for mesh: MeshInstance3D in far.find_children("*", "MeshInstance3D", true, false):
			mesh.visibility_range_begin = near_until
			mesh.visibility_range_begin_margin = 1.5
	set_tint(tint)
	if Engine.is_editor_hint() or ember_light <= 0.0:
		return
	_ember = OmniLight3D.new()
	_ember.position = ember_at
	_ember.light_color = Color(1.0, 0.62, 0.34)
	_ember.omni_range = 3.2
	_ember.distance_fade_enabled = true
	_ember.distance_fade_begin = 22.0   # gone before the light version of the house takes over, which has no room inside
	_ember.distance_fade_length = 8.0
	_ember.light_energy = ember_light
	_ember.set_script(preload("res://scripts/world/flame.gd"))
	add_child(_ember)
	add_to_group("look_listener")
	set_hour(AirListener.hour_now(get_tree()))


func set_tint(new_tint: Color) -> void:
	tint = new_tint
	if is_node_ready() or is_inside_tree():
		for mesh: MeshInstance3D in find_children("*", "MeshInstance3D", true, false):
			mesh.set_instance_shader_parameter("tint", tint)


func set_hour(hour: ValleyLook.Hour) -> void:
	_ember.base = ember_light * [0.0, 0.45, 1.0][hour]
	_ember.visible = hour != ValleyLook.Hour.DAY
