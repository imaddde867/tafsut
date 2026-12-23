extends SceneTree
## Regression checks for bugs found in the 2026-12-18 review. Prints PASS/FAIL per check.
## Run:  godot --headless --fixed-fps 60 --path . --script res://tests/regressions.gd

var arena: Node
var hero: Hero
var brute: Brute
var fails := 0


func _initialize() -> void:
	_run()


func phys(n: int) -> void:
	for i in n:
		await physics_frame


func check(name: String, ok: bool, detail := "") -> void:
	print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  " + detail))
	fails += int(not ok)


func fresh() -> void:
	if arena:
		arena.queue_free()
		await phys(2)
	Engine.time_scale = 1.0
	arena = load("res://scenes/levels/arena.tscn").instantiate()
	root.add_child(arena)
	await phys(3)
	hero = arena.get_node("Hero")
	brute = arena.get_node("Brute")
	brute.global_position = Vector3(20, 0, 20)  # out of the way unless a test needs it
	brute.reset_physics_interpolation()
	await phys(5)


func _run() -> void:
	# 1. No jumping out of hit stun.
	await fresh()
	hero.take_hit(HitData.make(5, Vector3.ZERO))
	Input.action_press("jump")
	await phys(3)
	Input.action_release("jump")
	check("no jump during hit stun", hero.velocity.y <= 0.0 and hero.state == Hero.State.STUN, "vy=%s" % hero.velocity.y)

	# 2. A hit late in a dodge ends the roll.
	await fresh()
	Input.action_press("move_right")
	await phys(2)
	var e := InputEventAction.new()
	e.action = "dodge"
	e.pressed = true
	Input.parse_input_event(e)
	await phys(21)  # past the i-frames (0.30 s), still rolling
	Input.action_release("move_right")
	hero.take_hit(HitData.make(5, Vector3.ZERO))
	await phys(40)
	check("hit ends dodge", hero.state == Hero.State.FREE and hero.visual.rotation.x == 0.0, "state=%s" % hero.state)

	# 3. Killing the brute while groggy hides FATAL, also after respawn.
	await fresh()
	brute.apply_poise(1000.0)
	await phys(2)
	var shown := brute._fatal_label.visible
	brute.take_hit(HitData.make(9999, Vector3.ZERO))
	await phys(2)
	var hidden_dead := not brute._fatal_label.visible
	await phys(60 * 4)
	check("FATAL label lifecycle", shown and hidden_dead and not brute._fatal_label.visible and brute.is_alive())

	# 4. Fatal target freed mid-swing: hero recovers.
	await fresh()
	brute.global_position = hero.global_position + Vector3(0, 0, -1.5)
	brute.reset_physics_interpolation()
	await phys(2)
	brute.apply_poise(1000.0)
	await phys(1)
	var a := InputEventAction.new()
	a.action = "attack"
	a.pressed = true
	Input.parse_input_event(a)
	await phys(3)
	var in_fatal := hero.state == Hero.State.FATAL
	brute.queue_free()
	await phys(60)
	check("freed fatal target", in_fatal and hero.state == Hero.State.FREE, "in_fatal=%s state=%s" % [in_fatal, hero.state])

	# 5. Overlapping hit-stops always restore time.
	await fresh()
	HitStop.request(0.096)
	HitStop.request(0.09)
	HitStop.request(0.02)
	await create_timer(0.3, true, false, true).timeout
	check("hit-stop restores time", Engine.time_scale == 1.0, "scale=%s" % Engine.time_scale)

	# 6. Lock-on drops a freed target.
	await fresh()
	var dummy := arena.get_node("Dummy") as Dummy
	dummy.global_position = hero.global_position + Vector3(0, 0, -4)
	dummy.reset_physics_interpolation()
	await phys(2)
	var l := InputEventAction.new()
	l.action = "lock_on"
	l.pressed = true
	Input.parse_input_event(l)
	await phys(2)
	var locked := hero.camera_rig.is_locked()
	dummy.queue_free()
	await phys(3)
	check("lock drops freed target", locked and not hero.camera_rig.is_locked())

	# 7. A roll asked for during a swing is forgotten when a hit interrupts it.
	for damage: int in [5, 9999]:
		await fresh()
		hero._on_attack_pressed()
		while not hero._in_hit_window():
			await phys(1)
		hero._try_dodge()
		var asked := hero._dodge_queued
		hero.take_hit(HitData.make(damage, Vector3.ZERO))
		var rolled := false
		for i in 180:
			await phys(1)
			rolled = rolled or hero.state == Hero.State.DODGE
		check("no roll by itself after a %s hit" % ("deadly" if damage > 100 else "normal"), asked and not rolled and hero.is_alive())

	# 8. Attack pressed during a roll toward a groggy enemy is a Fatal Attack.
	await fresh()
	brute.global_position = hero.global_position + Vector3(0, 0, -5.5)
	brute.reset_physics_interpolation()
	Input.action_press("move_forward")
	await phys(2)
	brute.apply_poise(1000.0)
	hero._try_dodge()
	await phys(5)
	hero._on_attack_pressed()
	while hero.state == Hero.State.DODGE:
		await phys(1)
	Input.action_release("move_forward")
	check("roll into a Fatal Attack", hero.state == Hero.State.FATAL, "state=%s" % hero.state)

	# 9. Nothing hits through a wall, and the same blows land without it.
	for walled: bool in [false, true]:
		for blow: String in ["swing", "fatal", "slam"]:
			await fresh()
			hero.global_position = Vector3(0, 0, 11)
			hero.reset_physics_interpolation()
			hero.camera_rig._target_yaw = 0.0
			hero.camera_rig.rotation.y = 0.0
			brute.moveset = [] as Array[AttackData]
			brute.aggro_range = 0.0
			brute.global_position = Vector3(0, 0, 9.3)
			brute.pivot.rotation.y = PI
			brute.reset_physics_interpolation()
			if walled:
				_add_wall()
			await phys(5)
			var before := brute.health if blow != "slam" else hero.health
			if blow == "slam":
				brute._start_attack(load("res://resources/attacks/brute/slam.tres") as AttackData)
			else:
				if blow == "fatal":
					brute.apply_poise(1000.0)
				hero._on_attack_pressed()
			await phys(60)
			var after := brute.health if blow != "slam" else hero.health
			check("%s %s" % [blow, "stopped by a wall" if walled else "lands in the open"], (after == before) == walled, "%d -> %d" % [before, after])

	# 10. The giant doesn't waste blows on a stone between him and the hero. He must walk around it instead.
	for walled: bool in [false, true]:
		await fresh()
		hero.global_position = Vector3(0, 0, 11)
		hero.reset_physics_interpolation()
		brute.global_position = Vector3(0, 0, 9.3)
		brute.reset_physics_interpolation()
		if walled:
			_add_wall()
		var swung := false
		for i in 60:
			await phys(1)
			swung = swung or brute.state == Brute.State.WINDUP
		check("giant %s" % ("doesn't swing at a wall" if walled else "swings in the open"), swung != walled)

	print("REGRESSIONS ", "OK" if fails == 0 else "%d FAILED" % fails)
	quit(fails)


func _add_wall() -> void:
	var wall := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	shape.shape = BoxShape3D.new()
	(shape.shape as BoxShape3D).size = Vector3(3, 3, 0.3)
	wall.add_child(shape)
	arena.add_child(wall)
	wall.global_position = Vector3(0, 1.5, 10.2)
