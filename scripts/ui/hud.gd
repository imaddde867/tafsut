extends CanvasLayer
## On-screen HUD: hero health and stamina bars (top left), feedback popups, controls help,
## and a "You fell" message on death.
## Built in code to keep the scene file trivial; listens to the hero's signals.

const BONE := Color(0.95, 0.89, 0.78)
const OCHRE := Color(0.86, 0.59, 0.25)
const CLAY := Color(0.80, 0.24, 0.13)
const INK := Color(0.07, 0.05, 0.04)

var _bar: ProgressBar
var _message: Label
var _stamina_bar: ProgressBar
var _hero: Hero
var _popup: Label
var _popup_tween: Tween
var _bar_tween: Tween


func _ready() -> void:
	Controls.fit_to_system()
	PlayerSettings.read()
	add_child(PauseMenu.new())
	_bar = _thin_bar(Vector2(40, 40), Vector2(330, 7), BONE)
	_stamina_bar = _thin_bar(Vector2(40, 53), Vector2(250, 4), OCHRE)

	_message = Label.new()
	_message.text = "You fell"
	_message.add_theme_font_size_override("font_size", 84)
	_message.add_theme_color_override("font_color", BONE)
	_soft(_message)
	_message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_message.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_message.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_message.visible = false
	add_child(_message)

	var help := Label.new()
	help.text = Controls.help()
	help.add_theme_font_size_override("font_size", 16)
	_soft(help)
	help.modulate = Color(BONE, 0.62)
	help.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	help.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	help.offset_top = -78
	help.offset_bottom = -16
	help.offset_left = -500
	help.offset_right = 500
	help.name = "Help"
	add_child(help)

	_popup = Label.new()
	_popup.add_theme_font_size_override("font_size", 40)
	_soft(_popup)
	_popup.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_popup.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	_popup.offset_top = -220
	_popup.offset_bottom = -160
	_popup.offset_left = -300
	_popup.offset_right = 300
	_popup.modulate.a = 0.0
	add_child(_popup)

	var hero := get_tree().get_first_node_in_group("player") as Hero
	_hero = hero
	if hero:
		hero.health_changed.connect(_on_health_changed)
		hero.died.connect(func() -> void: _message.visible = true)
		hero.respawned.connect(func() -> void: _message.visible = false)
		hero.popup.connect(_on_popup)
		_on_health_changed(hero.health, hero.max_health)


## Letters lie on a soft shadow instead of a hard outline.
static func _soft(label: Label) -> void:
	label.add_theme_color_override("font_shadow_color", Color(INK, 0.55))
	label.add_theme_constant_override("shadow_offset_x", 0)
	label.add_theme_constant_override("shadow_offset_y", 1)
	label.add_theme_constant_override("shadow_outline_size", 7)


## A plain line with a dark hem: readable on bright sky and at night, and no more than that.
func _thin_bar(at: Vector2, size: Vector2, color: Color) -> ProgressBar:
	var bar := ProgressBar.new()
	bar.show_percentage = false  # before the size: a bar is never thinner than its text
	bar.position = at
	bar.size = size
	var fill := StyleBoxFlat.new()
	fill.bg_color = color
	var back := StyleBoxFlat.new()
	back.bg_color = Color(INK, 0.45)
	back.set_expand_margin_all(1.5)
	bar.add_theme_stylebox_override("fill", fill)
	bar.add_theme_stylebox_override("background", back)
	add_child(bar)
	return bar


func _on_health_changed(current: int, maximum: int) -> void:
	_bar.max_value = maximum
	(_bar.get_theme_stylebox("fill") as StyleBoxFlat).bg_color = CLAY if current < maximum * 0.3 else BONE
	if _bar_tween:
		_bar_tween.kill()
	_bar_tween = create_tween()
	_bar_tween.tween_property(_bar, "value", float(current), 0.15)


func _process(_delta: float) -> void:
	if _hero:
		_stamina_bar.max_value = _hero.max_stamina
		_stamina_bar.value = _hero.stamina


## Short feedback text (Perfect Guard, Guard Broken, Fatal Attack) that fades out.
func _on_popup(text: String) -> void:
	_popup.text = text
	_popup.modulate = BONE if text != "Guard Broken" else Color(CLAY.lightened(0.25), 1.0)
	if _popup_tween:
		_popup_tween.kill()
	_popup_tween = create_tween()
	_popup_tween.tween_interval(0.5)
	_popup_tween.tween_property(_popup, "modulate:a", 0.0, 0.4)


func _input(event: InputEvent) -> void:
	Controls.note(event)
	(get_node("Help") as Label).text = Controls.help()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_help"):
		var help := get_node("Help") as Label
		help.visible = not help.visible
