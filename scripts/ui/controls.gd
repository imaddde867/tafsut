class_name Controls
extends RefCounted
## Which device the player is using right now, and what its buttons are called on screen.
## The HUD feeds it every input event; anything that shows a button asks it for the name.

const GAMEPAD_HELP := """RB attack   |   LB guard (tap just before a hit = Perfect Guard)   |   B dodge   |   A jump
Left stick click sprint   |   R3 lock on   |   Right stick flick switch target   |   X talk / use   |   Back hide"""
const KEYBOARD_HELP := """WASD move   |   %s (hold) sprint   |   LMB attack   |   RMB guard (tap just before a hit = Perfect Guard)
Shift dodge   |   Space jump   |   Q / MMB lock on   |   Wheel or flick switch target   |   E talk / use
F1 hide   |   F2 bodies / capsules   |   F11 fullscreen   |   Esc free the mouse"""

static var gamepad := false


## Remembers the device of a real press or a clear stick push (a resting stick drifts a little).
static func note(event: InputEvent) -> void:
	var stick := event as InputEventJoypadMotion
	if event is InputEventJoypadButton or (stick and absf(stick.axis_value) > 0.5):
		gamepad = true
	elif event is InputEventKey or event is InputEventMouseButton:
		gamepad = false


static func interact_name() -> String:
	return "X" if gamepad else "E"


static func help() -> String:
	return GAMEPAD_HELP if gamepad else KEYBOARD_HELP % ("Option" if _is_mac() else "Ctrl")


## macOS turns Ctrl + left click into a right click, so attacking out of a sprint would guard.
## There, sprint moves from Ctrl to Option.
static func fit_to_system() -> void:
	if _is_mac():
		use_option_to_sprint()


static func use_option_to_sprint() -> void:
	for event in InputMap.action_get_events("sprint"):
		if event is InputEventKey:
			InputMap.action_erase_event("sprint", event)
	var key := InputEventKey.new()
	key.physical_keycode = KEY_ALT
	InputMap.action_add_event("sprint", key)


static func _is_mac() -> bool:
	return OS.get_name() == "macOS"
