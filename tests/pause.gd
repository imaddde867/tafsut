extends SceneTree
## Pausing freezes the fight completely, and no press meant for the menu reaches the hero.
## Run:  godot --headless --fixed-fps 60 --path . --script res://tests/pause.gd

var fails := 0
var hero: Hero
var brute: Brute
var menu: PauseMenu


func _initialize() -> void:
	_run()


func check(title: String, ok: bool, detail := "") -> void:
	print(("PASS " if ok else "FAIL ") + title + ("" if ok else "  " + detail))
	fails += int(not ok)


func phys(n: int) -> void:
	for i in n:
		await physics_frame


func key(code: Key) -> void:
	for pressed: bool in [true, false]:
		var e := InputEventKey.new()
		e.physical_keycode = code
		e.keycode = code
		e.pressed = pressed
		Input.parse_input_event(e)
		await phys(2)


func pad(button: JoyButton) -> void:
	for pressed: bool in [true, false]:
		var e := InputEventJoypadButton.new()
		e.button_index = button
		e.pressed = pressed
		Input.parse_input_event(e)
		await phys(2)


func click(at: Vector2) -> void:
	for pressed: bool in [true, false]:
		var e := InputEventMouseButton.new()
		e.button_index = MOUSE_BUTTON_LEFT
		e.position = root.get_final_transform() * at
		e.global_position = e.position
		e.pressed = pressed
		Input.parse_input_event(e)
		await phys(2)


## True if the hero does nothing but stand for a moment.
func hero_idle() -> bool:
	for i in 20:
		if hero.state != Hero.State.FREE or not hero.is_on_floor() or hero._queued:
			return false
		await phys(1)
	return true


func _run() -> void:
	var arena := (load("res://scenes/levels/arena.tscn") as PackedScene).instantiate()
	root.add_child(arena)
	await phys(5)
	hero = arena.get_node("Hero")
	brute = arena.get_node("Brute")
	menu = arena.find_children("*", "PauseMenu", true, false)[0]
	brute.moveset = [] as Array[AttackData]
	brute.global_position = hero.global_position + Vector3(0, 0, -2)
	brute.reset_physics_interpolation()
	await phys(5)

	# Freeze in the middle of a windup, then let it land.
	brute._start_attack(load("res://resources/attacks/brute/slam.tres") as AttackData)
	await phys(6)
	await key(KEY_ESCAPE)
	var left := brute._timer
	var where := hero.global_position
	Input.action_press("move_right")
	await phys(120)
	check("Esc freezes the fight", menu.is_open() and paused and brute._timer == left and brute.state == Brute.State.WINDUP and hero.global_position == where and hero.health == 100)
	Input.action_release("move_right")
	await key(KEY_ESCAPE)
	await phys(60)
	check("Esc again goes on where it stopped", not menu.is_open() and not paused and hero.health < 100, "hp %d" % hero.health)
	brute.aggro_range = 0.0
	brute._enter(Brute.State.IDLE)
	brute.global_position = Vector3(12, 0, 12)
	await phys(60)

	# Every way out of the menu, with buttons that also attack, jump and dodge.
	await pad(JOY_BUTTON_START)
	var opened := menu.is_open()
	await pad(JOY_BUTTON_A)
	check("gamepad: Start opens, A continues, no jump", opened and not menu.is_open() and await hero_idle())
	await pad(JOY_BUTTON_START)
	await pad(JOY_BUTTON_B)
	check("gamepad: B goes back, no roll", not menu.is_open() and await hero_idle())
	await key(KEY_ESCAPE)
	await key(KEY_SPACE)
	check("Space on Continue, no jump", not menu.is_open() and await hero_idle())
	for code: Key in [KEY_SPACE, KEY_ENTER]:
		await key(KEY_ESCAPE)
		for pressed: bool in [true, false]:  # a tap so quick that both land in one tick
			var e := InputEventKey.new()
			e.physical_keycode = code
			e.keycode = code
			e.pressed = pressed
			Input.parse_input_event(e)
		await phys(2)
		check("quick tap on Continue, no jump", not menu.is_open() and await hero_idle())
	await key(KEY_ESCAPE)
	await click(menu._continue.get_global_rect().get_center())
	check("click on Continue, no attack", not menu.is_open() and await hero_idle())
	await key(KEY_ESCAPE)
	await click(Vector2(30, 300))
	check("click beside the buttons does nothing", menu.is_open())

	# Controls and Quit.
	await pad(JOY_BUTTON_DPAD_DOWN)
	await pad(JOY_BUTTON_A)
	check("controls for the device in use", menu._note.text.contains("RB attack") and menu.is_open(), menu._note.text)
	await key(KEY_SHIFT)
	check("controls follow a change of device", menu._note.text.contains("WASD"), menu._note.text)
	var quits := [0]
	menu.quit_game = func() -> void: quits[0] += 1
	var before := [PlayerSettings.quality, PlayerSettings.volume, PlayerSettings.mouse]
	await pad(JOY_BUTTON_DPAD_DOWN)
	await pad(JOY_BUTTON_A)
	check("a setting changes and says so", PlayerSettings.quality != before[0] and (root.gui_get_focus_owner() as Button).text.ends_with(PlayerSettings.QUALITY_NAMES[PlayerSettings.quality]))
	PlayerSettings.quality = before[0]
	for i in 8:
		if not menu._quit.has_focus():
			await pad(JOY_BUTTON_DPAD_DOWN)
	await pad(JOY_BUTTON_A)
	var asked: bool = quits[0] == 0 and menu._note.text.contains("not saved")
	await pad(JOY_BUTTON_A)
	check("quit asks once", asked and quits[0] == 1, "%s" % quits[0])
	await key(KEY_ESCAPE)
	await key(KEY_ESCAPE)
	for i in 8:
		if not menu._quit.has_focus():
			await pad(JOY_BUTTON_DPAD_DOWN)
	await pad(JOY_BUTTON_A)
	check("and asks again next time", quits[0] == 1 and menu._note.text.contains("not saved"), "%s" % quits[0])
	await key(KEY_ESCAPE)

	# Leaving the window.
	root.propagate_notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	await phys(2)
	check("losing the window pauses", menu.is_open() and paused)
	arena.queue_free()
	await phys(3)
	check("a level that goes away doesn't stay frozen", not paused)

	# A freeze frame that ends while paused must not leave the game in slow motion.
	arena = (load("res://scenes/levels/arena.tscn") as PackedScene).instantiate()
	root.add_child(arena)
	await phys(3)
	menu = arena.find_children("*", "PauseMenu", true, false)[0]
	HitStop.request(0.1)
	menu.open()
	await create_timer(0.3, true, false, true).timeout
	menu.close()
	check("normal speed after pausing during an impact", Engine.time_scale == 1.0)
	print("PAUSE ", "OK" if fails == 0 else "%d FAILED" % fails)
	quit(fails)
