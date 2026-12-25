class_name StoryUI
extends CanvasLayer
## Prompts ("E  Talk", or the gamepad button), spoken lines at the bottom of the screen, and place names.
## It finds the nearest Interactable in reach; the level answers through `lines_for`.

signal conversation_ended(id: StringName)

const INK := Color(0.07, 0.05, 0.04, 0.82)
const CREAM := Color(0.95, 0.89, 0.78)
const GOLD := Color(0.86, 0.62, 0.30)

## Set by the level: func(id: StringName) -> PackedStringArray. Empty result = use the node's own lines.
var lines_for: Callable

var _hero: Hero
var _near: Interactable
var _talking: Interactable
var _lines: PackedStringArray
var _line := 0
var _want := false

var _prompt: Label
var _panel: PanelContainer
var _speaker: Label
var _text: Label
var _more: Label
var _place: Label
var _place_tween: Tween
var _text_tween: Tween
var _dark: ColorRect


func _ready() -> void:
	_hero = get_tree().get_first_node_in_group("player") as Hero
	_dark = ColorRect.new()
	_dark.color = Color.BLACK
	_dark.modulate.a = 0.0
	_dark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_dark.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_dark)
	_prompt = _label(22, CREAM)
	_prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_prompt.visible = false
	add_child(_prompt)

	_panel = PanelContainer.new()
	# No box: the words stand on a shade that fades out to all sides.
	var fade := Gradient.new()
	fade.colors = PackedColorArray([Color(INK, 0.72), Color(INK, 0.5), Color(INK, 0.0)])
	fade.offsets = PackedFloat32Array([0.0, 0.45, 1.0])
	var shade := GradientTexture2D.new()
	shade.gradient = fade
	shade.fill = GradientTexture2D.FILL_RADIAL
	shade.fill_from = Vector2(0.5, 0.5)
	shade.fill_to = Vector2(1.0, 0.5)
	var box := StyleBoxTexture.new()
	box.texture = shade
	box.expand_margin_left = 190
	box.expand_margin_right = 190
	box.expand_margin_top = 46
	box.expand_margin_bottom = 46
	box.content_margin_left = 34
	box.content_margin_right = 34
	box.content_margin_top = 14
	box.content_margin_bottom = 12
	_panel.add_theme_stylebox_override("panel", box)
	_panel.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	_panel.offset_left = -430
	_panel.offset_right = 430
	_panel.offset_top = -270
	_panel.offset_bottom = -110
	_panel.visible = false
	add_child(_panel)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 8)
	_panel.add_child(col)
	_speaker = _label(20, GOLD)
	_speaker.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(_speaker)
	_text = _label(27, CREAM)
	_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_text.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(_text)
	_more = _label(16, Color(CREAM, 0.6))
	_more.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(_more)

	_place = _label(58, CREAM)
	_place.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_place.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_place.offset_left = -600
	_place.offset_right = 600
	_place.offset_top = 110
	_place.offset_bottom = 180
	_place.modulate.a = 0.0
	add_child(_place)


func _label(size: int, color: Color) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_shadow_color", Color(INK, 0.6))
	l.add_theme_constant_override("shadow_offset_x", 0)
	l.add_theme_constant_override("shadow_offset_y", 1)
	l.add_theme_constant_override("shadow_outline_size", 8)
	return l


## Shows a place name (or a short closing note) for a few seconds.
func announce(text: String, hold := 2.2) -> void:
	_place.text = text
	if _place_tween:
		_place_tween.kill()
	_place_tween = create_tween()
	_place_tween.tween_property(_place, "modulate:a", 1.0, 0.8)
	_place_tween.tween_interval(hold)
	_place_tween.tween_property(_place, "modulate:a", 0.0, 1.2)


## Darkens the whole picture (1) or clears it again (0).
func fade(darkness: float, seconds: float) -> void:
	var tween := create_tween()
	tween.tween_property(_dark, "modulate:a", darkness, seconds)
	await tween.finished


func is_talking() -> bool:
	return _talking != null


func current_text() -> String:
	return _text.text if _talking else ""


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("interact"):
		_want = true


func _physics_process(_delta: float) -> void:
	if not is_instance_valid(_hero):
		return
	var want := _want
	_want = false
	if _talking:
		var gone := not is_instance_valid(_talking) or _flat_distance(_talking) > _talking.reach + 2.5
		if gone or _hero.is_dead() or _hero.state == Hero.State.STUN:
			_close(false)
		elif want:
			_next()
		return
	_near = _find_nearest()
	if want and _near:
		_open(_near)


func _process(_delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	var spot := Vector3.ZERO
	var show_it := _near != null and _talking == null and cam != null and is_instance_valid(_near)
	if show_it:
		spot = _near.global_position + Vector3(0, _near.marker_height, 0)
		show_it = not cam.is_position_behind(spot)
	_prompt.visible = show_it
	if _talking:
		_more.text = Controls.interact_name() + ("   next" if _line < _lines.size() - 1 else "   close")
	if show_it:
		_prompt.text = Controls.interact_name() + "   " + _near.prompt
		_prompt.reset_size()
		var p := cam.unproject_position(spot) - _prompt.size * 0.5
		var view := get_viewport().get_visible_rect().size
		_prompt.position = p.clamp(Vector2(20, 90), view - _prompt.size - Vector2(20, 120))


func _flat_distance(n: Node3D) -> float:
	var d := n.global_position - _hero.global_position
	return Vector2(d.x, d.z).length()


## Nearest thing in reach. Nothing while fighting: a locked-on hero has other worries.
func _find_nearest() -> Interactable:
	if _hero.is_dead() or _hero.camera_rig.is_locked():
		return null
	var best: Interactable = null
	var best_d := INF
	for node in get_tree().get_nodes_in_group("interactable"):
		var it := node as Interactable
		var d := _flat_distance(it)
		if it.enabled and d <= it.reach and d < best_d:
			best = it
			best_d = d
	return best


func _open(it: Interactable) -> void:
	it.used.emit()
	_lines = lines_for.call(it.id) if lines_for.is_valid() else PackedStringArray()
	if _lines.is_empty():
		_lines = it.lines
	if _lines.is_empty():
		return
	_talking = it
	_line = 0
	_speaker.text = it.speaker
	_speaker.visible = it.speaker != ""
	_panel.visible = true
	_show_line()


func _show_line() -> void:
	_text.text = _lines[_line]
	_text.visible_ratio = 0.0
	if _text_tween:
		_text_tween.kill()
	_text_tween = create_tween()
	_text_tween.tween_property(_text, "visible_ratio", 1.0, _lines[_line].length() * 0.018)


func _next() -> void:
	if _text.visible_ratio < 1.0:  # first press finishes the line, the second moves on
		_text_tween.kill()
		_text.visible_ratio = 1.0
		return
	_line += 1
	if _line < _lines.size():
		_show_line()
	else:
		_close(true)


func _close(finished: bool) -> void:
	var id: StringName = _talking.id if is_instance_valid(_talking) else &""
	_talking = null
	_panel.visible = false
	if finished:
		conversation_ended.emit(id)
