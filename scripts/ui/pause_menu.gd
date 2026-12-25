class_name PauseMenu
extends CanvasLayer
## Freezes the game and shows Continue, Controls, a few settings and Quit. The HUD adds one to every level.
## Opens with Esc or Start, and by itself when the window loses focus.
## It keeps running while the rest of the game is paused, so it also owns the fullscreen key.

const INK := Color(0.07, 0.05, 0.04, 0.62)
const CREAM := Color(0.95, 0.89, 0.78)
const GOLD := Color(0.93, 0.66, 0.30)

## Replaced in tests, so that they don't really quit.
var quit_game := func() -> void: get_tree().quit()

var _buttons := VBoxContainer.new()
var _continue: Button
var _controls: Button
var _quit: Button
var _note := Label.new()     ## Under the buttons: the controls, or the warning before quitting.
var _sheet := StyleBoxFlat.new()
var _showing_controls := false
var _quit_asked := false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	layer = 10
	visible = false
	var shade := ColorRect.new()
	shade.color = INK
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(shade)
	var centre := CenterContainer.new()
	centre.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(centre)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 22)
	centre.add_child(column)
	var title := Label.new()
	title.text = "Paused"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 58)
	title.add_theme_color_override("font_color", CREAM)
	column.add_child(title)
	_buttons.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_buttons.add_theme_constant_override("separation", 6)
	column.add_child(_buttons)
	# Deferred: on a very quick tap the hero would still see this press as a jump.
	_continue = _button("Continue", close.call_deferred)
	_controls = _button("Controls", _on_controls)
	_setting(func() -> String: return "Picture: " + PlayerSettings.QUALITY_NAMES[PlayerSettings.quality], _next_quality)
	if get_tree().get_first_node_in_group("valley_look"):
		_setting(func() -> String: return "Hour: " + PlayerSettings.HOUR_NAMES[_look().hour], func() -> void: _look().set_hour((_look().hour + 1) % 3))
	_setting(func() -> String: return "Sound: %d%%" % PlayerSettings.volume, func() -> void: PlayerSettings.volume = posmod(PlayerSettings.volume - 20, 120))
	_setting(func() -> String: return "Mouse speed: %d%%" % PlayerSettings.mouse, func() -> void: PlayerSettings.mouse = PlayerSettings.mouse + 20 if PlayerSettings.mouse < 200 else 40)
	_quit = _button("Quit", _on_quit)
	_sheet.bg_color = Color(INK, 1.0)
	_sheet.set_corner_radius_all(6)
	_sheet.set_expand_margin_all(12)
	_note.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_note.custom_minimum_size.y = 84  # room for the controls, so the buttons don't jump
	_note.add_theme_font_size_override("font_size", 17)
	_note.add_theme_color_override("font_color", CREAM)
	column.add_child(_note)


func _button(text: String, pressed: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.flat = true
	b.custom_minimum_size = Vector2(260, 46)
	b.add_theme_font_size_override("font_size", 26)
	b.add_theme_color_override("font_color", Color(CREAM, 0.75))
	for state: String in ["font_focus_color", "font_pressed_color", "font_hover_pressed_color"]:
		b.add_theme_color_override(state, GOLD)
	# One highlight, whether by mouse or gamepad: it follows the focus, not the resting mouse.
	b.mouse_entered.connect(b.grab_focus)
	b.focus_entered.connect(func() -> void: b.add_theme_color_override("font_hover_color", GOLD))
	b.focus_exited.connect(func() -> void: b.add_theme_color_override("font_hover_color", Color(CREAM, 0.75)))
	if pressed.is_valid():
		b.pressed.connect(pressed)
	_buttons.add_child(b)
	return b


## A line that goes to its next value each time it is pressed.
func _setting(title: Callable, next: Callable) -> void:
	var b := _button(title.call(), Callable())
	b.add_theme_font_size_override("font_size", 21)
	b.custom_minimum_size.y = 36
	b.pressed.connect(func() -> void:
		next.call()
		PlayerSettings.write()
		b.text = title.call())
	visibility_changed.connect(func() -> void: b.text = title.call())


func _next_quality() -> void:
	PlayerSettings.quality = (PlayerSettings.quality + 1) % 3
	if _look():
		_look().set_quality(PlayerSettings.quality)


func _look() -> ValleyLook:
	return get_tree().get_first_node_in_group("valley_look") as ValleyLook


func is_open() -> bool:
	return visible


func open() -> void:
	if visible:
		return
	visible = true
	_say("")
	_quit_asked = false
	get_tree().paused = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_continue.grab_focus()


func close() -> void:
	if not visible:
		return
	visible = false
	get_tree().paused = false
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _exit_tree() -> void:
	if visible:
		get_tree().paused = false  # a level that goes away must not leave the game frozen


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and is_node_ready():
		open()


## Before the buttons and the game see it, so no press that belongs to the menu reaches the hero.
func _input(event: InputEvent) -> void:
	Controls.note(event)
	if visible and _showing_controls:
		_note.text = Controls.help()
	var key := event as InputEventKey
	if key and key.pressed and not key.echo and key.physical_keycode == KEY_F11:
		var full := DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_MAXIMIZED if full else DisplayServer.WINDOW_MODE_FULLSCREEN)
	if event.is_action_pressed("pause"):
		if visible:
			close()
		else:
			open()
		get_viewport().set_input_as_handled()
	elif visible and event.is_action_pressed("ui_cancel"):  # B on a gamepad
		close()
		get_viewport().set_input_as_handled()


func _on_controls() -> void:
	_quit_asked = false
	_say(Controls.help())
	_showing_controls = true


## Text under the buttons, on a dark sheet so that a conversation behind the menu doesn't shine through.
func _say(text: String) -> void:
	_showing_controls = false
	_note.text = text
	if text == "":
		_note.remove_theme_stylebox_override("normal")
	else:
		_note.add_theme_stylebox_override("normal", _sheet)


## Nothing is saved yet, so quitting asks once.
func _on_quit() -> void:
	if _quit_asked:
		quit_game.call()
		return
	_quit_asked = true
	_say("Your progress is not saved yet. Press Quit again to leave.")
