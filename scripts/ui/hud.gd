extends CanvasLayer
## On-screen HUD: hero health and stamina bars (top left), feedback popups, controls help,
## and a "You fell" message on death.
## Built in code to keep the scene file trivial; listens to the hero's signals.

var _bar: ProgressBar
var _message: Label
var _stamina_bar: ProgressBar
var _hero: Hero
var _popup: Label
var _popup_tween: Tween
var _bar_tween: Tween


func _ready() -> void:
	Controls.fit_to_system()
	_bar = ProgressBar.new()
	_bar.show_percentage = false  # before the size: a bar is never thinner than its text
	_bar.position = Vector2(24, 24)
	_bar.size = Vector2(320, 20)
	var fill := StyleBoxFlat.new()
	fill.bg_color = Color(0.75, 0.15, 0.1)
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(0, 0, 0, 0.55)
	bg.border_color = Color(0.9, 0.8, 0.6, 0.8)
	bg.set_border_width_all(2)
	_bar.add_theme_stylebox_override("fill", fill)
	_bar.add_theme_stylebox_override("background", bg)
	add_child(_bar)

	_stamina_bar = ProgressBar.new()
	_stamina_bar.show_percentage = false
	_stamina_bar.position = Vector2(24, 50)
	_stamina_bar.size = Vector2(260, 12)
	var sfill := StyleBoxFlat.new()
	sfill.bg_color = Color(0.55, 0.75, 0.25)
	_stamina_bar.add_theme_stylebox_override("fill", sfill)
	_stamina_bar.add_theme_stylebox_override("background", bg)
	add_child(_stamina_bar)

	_message = Label.new()
	_message.text = "You fell"
	_message.add_theme_font_size_override("font_size", 72)
	_message.add_theme_color_override("font_color", Color(0.9, 0.2, 0.1))
	_message.add_theme_constant_override("outline_size", 10)
	_message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_message.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_message.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_message.visible = false
	add_child(_message)

	var help := Label.new()
	help.text = Controls.help()
	help.add_theme_font_size_override("font_size", 16)
	help.add_theme_constant_override("outline_size", 6)
	help.modulate = Color(1, 1, 1, 0.8)
	help.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	help.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	help.offset_top = -86
	help.offset_bottom = -16
	help.offset_left = -500
	help.offset_right = 500
	help.name = "Help"
	add_child(help)

	_popup = Label.new()
	_popup.add_theme_font_size_override("font_size", 40)
	_popup.add_theme_constant_override("outline_size", 8)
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


func _on_health_changed(current: int, maximum: int) -> void:
	_bar.max_value = maximum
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
	_popup.modulate = Color(1.0, 0.9, 0.6, 1.0) if text != "Guard Broken" else Color(1.0, 0.35, 0.25, 1.0)
	if _popup_tween:
		_popup_tween.kill()
	_popup_tween = create_tween()
	_popup_tween.tween_interval(0.5)
	_popup_tween.tween_property(_popup, "modulate:a", 0.0, 0.4)


func _input(event: InputEvent) -> void:
	Controls.note(event)
	(get_node("Help") as Label).text = Controls.help()


func _unhandled_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key and key.pressed and not key.echo and key.physical_keycode == KEY_F11:
		var full := DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_MAXIMIZED if full else DisplayServer.WINDOW_MODE_FULLSCREEN)
	if event.is_action_pressed("toggle_help"):
		var help := get_node("Help") as Label
		help.visible = not help.visible
