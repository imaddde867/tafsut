extends CanvasLayer
## On-screen HUD: hero health bar (top left) and a "You fell" message on death.
## Built in code to keep the scene file trivial; listens to the hero's signals.

var _bar: ProgressBar
var _message: Label
var _stamina_bar: ProgressBar
var _hero: Node


func _ready() -> void:
	_bar = ProgressBar.new()
	_bar.position = Vector2(24, 24)
	_bar.size = Vector2(320, 20)
	_bar.show_percentage = false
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
	_stamina_bar.position = Vector2(24, 50)
	_stamina_bar.size = Vector2(260, 12)
	_stamina_bar.show_percentage = false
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

	var hero := get_tree().get_first_node_in_group("player")
	_hero = hero
	if hero:
		hero.health_changed.connect(_on_health_changed)
		hero.died.connect(func() -> void: _message.visible = true)
		hero.respawned.connect(func() -> void: _message.visible = false)
		_on_health_changed(hero.health, hero.max_health)


func _on_health_changed(current: int, maximum: int) -> void:
	_bar.max_value = maximum
	create_tween().tween_property(_bar, "value", float(current), 0.15)


func _process(_delta: float) -> void:
	if _hero:
		_stamina_bar.max_value = _hero.max_stamina
		_stamina_bar.value = _hero.stamina
