extends SceneTree
## On-screen help and prompts name the right buttons, bars keep their size, numbers stay in training.
## Run:  godot --headless --fixed-fps 60 --path . --script res://tests/screen.gd

var fails := 0


func _initialize() -> void:
	_run()


func check(title: String, ok: bool, detail := "") -> void:
	print(("PASS " if ok else "FAIL ") + title + ("" if ok else "  " + detail))
	fails += int(not ok)


func phys(n: int) -> void:
	for i in n:
		await physics_frame


func press(event: InputEvent) -> void:
	event.set("pressed", true)
	Input.parse_input_event(event)
	await phys(3)


func _run() -> void:
	var level := (load("res://scenes/levels/first_valley.tscn") as PackedScene).instantiate()
	(level.get_node("Look") as ValleyLook).hour = ValleyLook.Hour.NIGHT   # the giant is only there at night
	root.add_child(level)
	await phys(5)
	var hero: Hero = level.get_node("Hero")
	var brute: Brute = level.get_node("Brute")
	var ui: StoryUI = level.get_node("StoryUI")
	var hud := level.get_node("HUD")
	var help: Label = hud.get_node("Help")
	var shepherd: Node3D = level.get_node("Life/Shepherd")
	hero.global_position = shepherd.global_position + Vector3(-1.7, 0.1, 0)
	hero.reset_physics_interpolation()
	hero.camera_rig._target_yaw = -PI * 0.5
	await phys(40)

	var key := InputEventKey.new()
	key.physical_keycode = KEY_F5
	await press(key)
	check("keyboard: prompt and help", ui._prompt.text.begins_with("E ") and help.text.contains("LMB attack"), ui._prompt.text)
	var button := InputEventJoypadButton.new()
	button.button_index = JOY_BUTTON_DPAD_UP
	await press(button)
	check("gamepad: prompt and help", ui._prompt.text.begins_with("X ") and help.text.contains("RB attack"), ui._prompt.text)
	button.button_index = JOY_BUTTON_X
	await press(button)
	check("gamepad: X talks, and says so", ui.is_talking() and ui._more.text.begins_with("X "), ui._more.text)
	var click := InputEventKey.new()
	click.physical_keycode = KEY_F5
	await press(click)
	check("back to the keyboard", ui._more.text.begins_with("E "), ui._more.text)

	check("bars are as thin as designed", hud._bar.size.y == 7.0 and hud._stamina_bar.size.y == 4.0, "%s %s" % [hud._bar.size, hud._stamina_bar.size])

	brute._enter(Brute.State.CHASE)
	brute.aggro_range = 1000.0
	brute.take_hit(HitData.make(50, Vector3.ZERO))
	await phys(2)
	check("valley: a health bar, no numbers", brute._health_fill.visible and is_equal_approx(brute._health_fill.scale.x, 0.75) and not brute.label.visible)
	brute.take_hit(HitData.make(9999, Vector3.ZERO))
	await phys(60)
	check("valley: nothing floats over the dead giant", not brute._health_bg.visible and not brute.label.visible and not brute._poise_bg.visible)
	level.queue_free()
	await phys(2)
	var arena := (load("res://scenes/levels/arena.tscn") as PackedScene).instantiate()
	root.add_child(arena)
	await phys(3)
	check("training room keeps the numbers", (arena.get_node("Brute") as Brute).label.visible and (arena.get_node("Dummy") as Dummy).label.visible)

	# On a Mac, sprint must not be a key that turns a left click into a right click.
	Controls.use_option_to_sprint()
	var names := InputMap.action_get_events("sprint").map(func(e: InputEvent) -> String: return e.as_text())
	var ctrl := InputEventKey.new()
	ctrl.physical_keycode = KEY_CTRL
	var option := InputEventKey.new()
	option.physical_keycode = KEY_ALT
	check("Mac: sprint on Option, gamepad kept", InputMap.event_is_action(option, "sprint") and not InputMap.event_is_action(ctrl, "sprint") and names.size() == 2, str(names))
	print("SCREEN ", "OK" if fails == 0 else "%d FAILED" % fails)
	quit(fails)
