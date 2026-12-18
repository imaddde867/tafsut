extends SceneTree
## Balance check: a button-masher bot must LOSE to the Brute, a skilled bot (perfect guard,
## dodge reds, punish recoveries, Fatal when groggy) must WIN.
## Run:  godot --headless --fixed-fps 60 --path . --script res://tests/balance_bots.gd

const FIGHTS := 4
const MAX_FRAMES := 60 * 120

var arena: Node
var hero: Node
var enemy: Node


func _initialize() -> void:
	_run()


func act(action: String, pressed := true) -> void:
	var e := InputEventAction.new()
	e.action = action
	e.pressed = pressed
	Input.parse_input_event(e)


func _run() -> void:
	for bot in ["masher", "skilled"]:
		var wins := 0
		for i in FIGHTS:
			seed(1000 + i)
			var won: bool = await _fight(bot)
			wins += int(won)
		print("BALANCE ", bot, " wins ", wins, "/", FIGHTS)
	quit()


## Bot helpers that read the Brute. Keep these in sync with enemy.gd's API.
func _enemy_state() -> String:
	return enemy.State.keys()[enemy.state]


func _windup_left() -> float:
	return enemy.time_to_strike()


func _unblockable() -> bool:
	return enemy.current_attack_unblockable()


func _fight(bot: String) -> bool:
	if arena:
		arena.queue_free()
		await physics_frame
	Engine.time_scale = 1.0
	for a in ["move_forward", "move_back", "move_left", "move_right", "guard", "jump"]:
		Input.action_release(a)
	arena = load("res://scenes/levels/arena.tscn").instantiate()
	root.add_child(arena)
	await physics_frame
	arena.get_node("Dummy").queue_free()
	hero = arena.get_node("Hero")
	enemy = arena.get_node("Brute")
	var hero_died := [false]
	hero.died.connect(func() -> void: hero_died[0] = true)
	var guarding := false
	var cooldown := 0
	for f in MAX_FRAMES:
		await physics_frame
		act("attack", false)
		act("dodge", false)
		act("lock_on", false)
		if hero_died[0]:
			return false
		if enemy.health <= 0:
			return true
		var to: Vector3 = enemy.global_position - hero.global_position
		to.y = 0.0
		var dist := to.length()
		if f == 5:
			act("lock_on")  # lock on: movement and attacks aim at the brute
		# Walk toward it (locked on, forward = toward target since the camera faces it).
		if dist > 1.9:
			Input.action_press("move_forward")
		else:
			Input.action_release("move_forward")
		cooldown -= 1
		if bot == "masher":
			if f % 8 == 0:
				act("attack")
			continue
		var st := _enemy_state()
		if st == "GROGGY":
			if cooldown <= 0:
				act("attack")
				cooldown = 20
			continue
		if st == "WINDUP" and _windup_left() <= 0.11:
			if _unblockable():
				if cooldown <= 0:
					Input.action_press("move_right")
					act("dodge")
					cooldown = 30
			elif not guarding:
				Input.action_press("guard")
				guarding = true
		elif guarding and st != "WINDUP" and st != "ATTACK":
			Input.action_release("guard")
			guarding = false
		if cooldown == 0:
			Input.action_release("move_right")
		if st == "RECOVER" and not guarding and cooldown <= 0 and dist < 2.6 and hero.stamina > 30.0:
			act("attack")
			cooldown = 12
	return false
