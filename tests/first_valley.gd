extends SceneTree
## Checks the first valley: every path can be walked, nobody can leave the land, the giant finds
## the hero around the stones, the small story works in any order, and fights come out as intended.
## Run:  godot --headless --fixed-fps 60 --path . --script res://tests/first_valley.gd -- [walk edge brute chase home story fight night]
## The parts are independent, so they can run side by side. No names = all of them.

const LEVEL := "res://scenes/levels/first_valley.tscn"
const PLACES := [[1, 85], [4, 60], [-51, 18], [-3, 8], [40, 15], [60, 5], [-6, -45]]  ## Spread over the paths.
const RING := Vector2(-6, -57.5)  ## Middle of the fighting ground.

var level: Node
var world: ValleyWorld
var hero: Hero
var brute: Brute
var fails := 0


func _initialize() -> void:
	_run()


func _run() -> void:
	var parts := OS.get_cmdline_user_args()
	for part: String in ["walk", "edge", "brute", "chase", "home", "story", "fight", "night"]:
		if parts.is_empty() or part in parts:
			print("-- ", part)
			await call("_" + part)
	print("FIRST VALLEY ", "OK" if fails == 0 else "%d FAILED" % fails)
	quit(fails)


# --- Helpers ------------------------------------------------------------------------------

func phys(n: int) -> void:
	for i in n:
		await physics_frame


func check(title: String, ok: bool, detail := "") -> void:
	print(("PASS " if ok else "FAIL ") + title + ("" if ok else "  " + detail))
	fails += int(not ok)


func act(action: String, pressed := true) -> void:
	var e := InputEventAction.new()
	e.action = action
	e.pressed = pressed
	Input.parse_input_event(e)


func tap(action: String) -> void:
	act(action)
	await phys(2)
	act(action, false)
	await phys(2)


func fresh() -> void:
	if level:
		level.queue_free()
		await phys(2)
	Engine.time_scale = 1.0
	for a in ["move_forward", "move_right", "guard", "jump"]:
		Input.action_release(a)
	level = load(LEVEL).instantiate()
	root.add_child(level)
	await phys(5)
	world = level.get_node("World")
	hero = level.get_node("Hero")
	brute = level.get_node("Brute")
	level.look.set_hour(ValleyLook.Hour.NIGHT)   # the giant is only there at night
	# The giant's walking map is prepared in the background, in real time; tests run faster than that.
	var map := brute.get_world_3d().navigation_map
	for i in 1000:
		if not NavigationServer3D.map_get_path(map, brute._home, brute._home + Vector3(0, 0, 8), true).is_empty():
			return
		OS.delay_msec(5)
		await physics_frame
	check("walking map is ready", false)


func place(body: Node3D, p: Vector2) -> void:
	body.global_position = Vector3(p.x, world.height(p.x, p.y) + 0.1, p.y)
	(body as CharacterBody3D).velocity = Vector3.ZERO
	body.reset_physics_interpolation()


func flat(body: Node3D) -> Vector2:
	return Vector2(body.global_position.x, body.global_position.z)


func face_to(p: Vector2) -> void:
	var to := p - flat(hero)
	var yaw := atan2(-to.x, -to.y)
	hero.camera_rig._target_yaw = yaw
	hero.camera_rig.rotation.y = yaw


## Walks the hero through the points like a player would. Returns "" or where it got stuck.
func walk(points: Array[Vector2]) -> String:
	Input.action_press("move_forward")
	var result := ""
	for p in points:
		var best := INF
		var idle := 0
		while flat(hero).distance_to(p) > 1.0:
			face_to(p)
			await phys(1)
			var d := flat(hero).distance_to(p)
			idle = 0 if d < best - 0.01 else idle + 1
			best = minf(best, d)
			if hero.global_position.y < world.height(hero.global_position.x, hero.global_position.z) - 0.6:
				result = "fell through at %s" % hero.global_position
			if idle > 60:
				result = "stuck at %s going to %s" % [hero.global_position.snappedf(0.1), p]
			if result:
				Input.action_release("move_forward")
				return result
	Input.action_release("move_forward")
	return ""


func points(list: Array) -> Array[Vector2]:
	var out: Array[Vector2] = []
	for p: Array in list:
		out.append(Vector2(p[0], p[1]))
	return out


func talk() -> Array[String]:
	var ui: StoryUI = level.ui
	var said: Array[String] = []
	await tap("interact")
	for i in 40:
		if not ui.is_talking():
			break
		if said.is_empty() or said[-1] != ui.current_text():
			said.append(ui.current_text())
		await tap("interact")
	return said


# --- Parts --------------------------------------------------------------------------------

func _walk() -> void:
	var routes := {
		"east path": [[1, 85], [1, 74], [5, 61], [18, 46], [33, 32], [40, 15], [41, -2], [43, -17], [34, -30], [19, -34], [6, -29.5], [-3, -28], [-6, -30.5], [-5, -42], [-5, -50]],
		"west path": [[1, 85], [1, 74], [-8, 60], [-22, 48], [-38, 36], [-51, 18], [-57, -2], [-50, -22], [-37, -34], [-24, -28.5], [-13, -26.5], [-6, -29.5], [-5, -42], [-5, -50]],
		"middle path": [[4, 60], [2, 44], [-6, 26], [-3, 8], [-9, -10], [-6, -28], [-5, -42], [-5, -50]],
		"ford to the lost stone": [[40, 12], [49, 8], [60, 5], [69, 0]],
		"path to the falling water": [[43, -17], [50, -19]],
		"up and over the mound": [[-6, -57], [-6, -76], [-6, -57]],
	}
	await fresh()
	brute.aggro_range = 0.0
	place(brute, Vector2(8, -58))
	for title: String in routes:
		for back in [false, true]:
			var way := points(routes[title])
			if back:
				way.reverse()
			place(hero, way[0])
			await phys(10)
			var problem := await walk(way)
			check(title + (" back" if back else ""), problem == "", problem)
	var rig := hero.camera_rig
	place(hero, Vector2(0.4, 85))
	face_to(Vector2(0.4, 0))
	await phys(90)
	check("camera framing unchanged", rig.camera.position.is_equal_approx(Vector3(0.15, 0, 2.8)) and rig.camera.fov == 52.0, "pos=%s" % rig.camera.position)


func _edge() -> void:
	await fresh()
	brute.aggro_range = 0.0
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://assets/models/valley/land/layout.json"))
	var fence := PackedVector2Array(points(data["boundary"]))
	var out := []
	var sunk := []
	# Run, jump and dodge straight at the edge of the land, everywhere along it.
	for i in fence.size():
		var a := fence[i]
		var b := fence[(i + 1) % fence.size()]
		for k in 3:
			var at := a.lerp(b, (k + 0.5) / 3.0)
			var outward := (b - a).orthogonal().normalized()
			if Geometry2D.is_point_in_polygon(at + outward, fence):
				outward = -outward
			place(hero, at - outward * 5.0)
			hero.stamina = hero.max_stamina
			face_to(at + outward * 10.0)
			Input.action_press("move_forward")
			for f in 110:
				if f % 36 == 20:
					Input.action_press("jump")
				elif f % 36 == 30:
					Input.action_release("jump")
					act("dodge")
				await phys(1)
				act("dodge", false)
			Input.action_release("jump")
			Input.action_release("move_forward")
			var p := flat(hero)
			if not Geometry2D.is_point_in_polygon(p, fence) and p.distance_to(Geometry2D.get_closest_point_to_segment(p, a, b)) > 1.0:
				out.append(p.snappedf(0.1))
			if hero.global_position.y < world.height(p.x, p.y) - 0.6:
				sunk.append(hero.global_position.snappedf(0.1))
	check("nobody leaves the land", out.is_empty(), str(out))
	# Run about at random: never through the ground, never trapped.
	var trapped := []
	seed(7)
	for i in 70:
		var p := Vector2(randf_range(-68, 85), randf_range(-90, 92))
		if not Geometry2D.is_point_in_polygon(p, fence):
			continue
		place(hero, p)
		await phys(20)
		var best := 0.0
		for turn in 4:  # some way out must exist
			var from := flat(hero)
			face_to(from + Vector2.from_angle(TAU * turn / 4 + i) * 10.0)
			Input.action_press("move_forward")
			await phys(50)
			Input.action_release("move_forward")
			best = maxf(best, flat(hero).distance_to(from))
		if best < 2.0:
			trapped.append(p.snappedf(0.1))
		var q := flat(hero)
		if hero.global_position.y < world.height(q.x, q.y) - 0.6:
			sunk.append(hero.global_position.snappedf(0.1))
	check("nobody falls through the ground", sunk.is_empty(), str(sunk))
	check("nobody gets trapped", trapped.is_empty(), str(trapped))


func _brute() -> void:
	await fresh()
	brute.moveset = [] as Array[AttackData]  # movement only
	hero.set_physics_process(false)
	brute.aggro_range = 80.0
	var stuck := []
	var slowest := 0.0
	var spots: Array[Vector2] = [Vector2(-6, -76), Vector2(-6, -36), Vector2(-32, -50), Vector2(18, -50), Vector2(3, -43)]
	for i in 14:
		spots.append(Vector2(-6, -64) + Vector2.from_angle(TAU * i / 14) * Vector2(18, 20))
	for i in 14:  # just outside the stones
		var p := Vector2(-6, -64) + Vector2.from_angle(TAU * (i + 0.5) / 14) * Vector2(25, 27)
		if p.y > -86:
			spots.append(p)
	for s in spots:
		place(hero, s)
		place(brute, RING)
		var t := 0
		while t < 60 * 16 and flat(brute).distance_to(flat(hero)) > 1.7:
			await phys(1)
			t += 1
		if t >= 60 * 16:
			stuck.append("%s (brute at %s)" % [s.snappedf(0.1), flat(brute).snappedf(0.1)])
		slowest = maxf(slowest, t / 60.0)
	check("giant reaches the hero everywhere at the ring", stuck.is_empty(), str(stuck))
	print("     slowest: %.1f s" % slowest)
	# Gives up when the hero runs far away, walks home, and is rested.
	await fresh()
	brute.health = 50
	place(hero, Vector2(0, 60))
	place(brute, Vector2(-3, -40))
	await phys(60 * 16)
	check("giant walks home and rests", flat(brute).distance_to(Vector2(brute._home.x, brute._home.z)) < 1.0 and brute.health == brute.max_health,
		"at %s hp %d" % [flat(brute), brute.health])


## Anywhere in the valley, not only at the ring: a hunting giant closes in.
func _chase() -> void:
	await fresh()
	brute.moveset = [] as Array[AttackData]  # movement only
	hero.set_physics_process(false)
	var data: Dictionary = (load("res://assets/models/valley/land/layout.json") as JSON).data
	var fence := PackedVector2Array(points(data["boundary"]))
	var map := brute.get_world_3d().navigation_map
	var bare := []
	for p: Array in PLACES:
		var at := Vector3(p[0], world.height(p[0], p[1]), p[1])
		if NavigationServer3D.map_get_closest_point(map, at).distance_to(at) > 1.0:
			bare.append(p)
	check("walking map covers the valley", bare.is_empty(), str(bare))
	# Something in the way that is easy to forget: villagers, and rocks too low to look like walls.
	var stuck := []
	for pair: Array in [[[2.7, 63], [2.7, 69.5]], [[-9.6, 70], [-9.6, 63.5]], [[20.8, 50], [20.8, 56.5]], [[-64.6, 2.5], [-64.6, -3.5]], [[4.8, 4.9], [10.8, 4.9]], [[7.8, 1.9], [7.8, 7.9]]]:
		var from := Vector2(pair[0][0], pair[0][1])
		var to := Vector2(pair[1][0], pair[1][1])
		if not await _reaches(from, to):
			stuck.append("%s to %s" % [from, to])
	check("giant walks around people and low rocks", stuck.is_empty(), str(stuck))
	seed(11)
	var lost := []
	var tried := 0
	for attempt in 2000:
		if tried == 60:
			break
		var from := Vector2(randf_range(-68, 85), randf_range(-40, 92))
		var to := from + Vector2.from_angle(randf() * TAU) * 13.0
		if not (Geometry2D.is_point_in_polygon(from, fence) and Geometry2D.is_point_in_polygon(to, fence)):
			continue
		var a := Vector3(from.x, world.height(from.x, from.y), from.y)
		var b := Vector3(to.x, world.height(to.x, to.y), to.y)
		# Skip spots nobody can stand on (inside a house, a rock, a tree) or that no path joins.
		var path := NavigationServer3D.map_get_path(map, a, b, true)
		if path.is_empty() or path[0].distance_to(a) > 0.6 or path[-1].distance_to(b) > 0.6:
			continue
		tried += 1
		if not await _reaches(from, to):
			lost.append("hero %s giant from %s now %s" % [to.snappedf(0.1), from.snappedf(0.1), flat(brute).snappedf(0.1)])
	check("giant closes in anywhere in the valley", lost.is_empty() and tried == 60, "%d tried %s" % [tried, lost])


func _reaches(from: Vector2, to: Vector2) -> bool:
	place(hero, to)
	place(brute, from)
	brute._enter(Brute.State.CHASE)
	for t in 60 * 20:
		if flat(brute).distance_to(flat(hero)) < 1.7:
			return true
		await phys(1)
	return false


## And from anywhere he gives up, he finds the way back to the stones and rests.
func _home() -> void:
	var lost := []
	for start: Vector2 in [Vector2(-3, 8), Vector2(2, 44), Vector2(4, 58), Vector2(40, 0), Vector2(-45, 5), Vector2(-28, 34), Vector2(22, 48),
			Vector2(5.4, 80.4), Vector2(21.8, 62.3), Vector2(-66.5, 0.5), Vector2(-25.5, 65.8)]:
		await fresh()
		for still: String in ["Life", "Hero"]:   # nobody else matters here, and the walks are long
			level.get_node(still).process_mode = Node.PROCESS_MODE_DISABLED
		brute.aggro_range = 0.0
		brute.health = 50
		place(brute, start)
		var t := 0
		while t < 60 * 80 and brute.health < brute.max_health:
			await phys(1)
			t += 1
		if brute.health < brute.max_health:
			lost.append("from %s stuck at %s" % [start, flat(brute).snappedf(0.1)])
	check("giant finds the way home from anywhere", lost.is_empty(), str(lost))


func _story() -> void:
	await fresh()
	var life := level.get_node("Life")
	for person: String in ["Shepherd", "Elder", "Grinder", "Watcher", "LostStoneNote", "Peg", "Footprints"]:
		var n: Node3D = life.get_node(person)
		var at := Vector2(n.global_position.x, n.global_position.z)
		var reached := false
		for k in 8:
			place(hero, at + Vector2.from_angle(TAU * k / 8) * 1.7)
			await phys(12)
			if level.ui._near == n:
				reached = true
				break
		var said := await talk() if reached else ([] as Array[String])
		check("%s speaks" % person, said.size() > 0, "reached=%s" % reached)
	# A first talk cut short starts over; once heard, only the reminder is left.
	await fresh()
	life = level.get_node("Life")
	var guide: Node3D = life.get_node("Shepherd")
	var beside := Vector2(guide.global_position.x, guide.global_position.z) + Vector2(-1.7, 0)
	place(hero, beside)
	await phys(8)
	await tap("interact")
	place(hero, Vector2(1, 80))
	await phys(5)
	place(hero, beside)
	await phys(8)
	var full := await talk()
	await phys(8)
	var short := await talk()
	check("a talk cut short starts over", full.size() == 3 and short.size() == 1, "%d %d" % [full.size(), short.size()])
	# Walking away ends a conversation.
	place(hero, Vector2(life.get_node("Elder").global_position.x, life.get_node("Elder").global_position.z) + Vector2(0, 1.7))
	await phys(5)
	await tap("interact")
	var talking: bool = level.ui.is_talking()
	place(hero, Vector2(1, 80))
	await phys(5)
	check("walking away ends a talk", talking and not level.ui.is_talking())
	# Spring: heals and becomes the place to wake up.
	hero.health = 20
	place(hero, Vector2(life.get_node("Spring").global_position.x, life.get_node("Spring").global_position.z))
	await phys(5)
	await talk()
	check("the water heals", hero.health == hero.max_health and level.drank, "hp %d" % hero.health)
	# Falling: hero wakes at the water, the giant is rested.
	brute.take_hit(HitData.make(30, Vector3.ZERO, 0.0, hero, false))
	place(hero, RING + Vector2(0, 5))
	hero.take_hit(HitData.make(9999, Vector3.ZERO, 0.0, brute, true))
	var t := 0
	while (t < 600) and (hero.is_dead() or t < 10):
		await phys(1)
		t += 1
	await phys(5)
	check("falling: wake at the water, giant rested", flat(hero).distance_to(Vector2(50, -19)) < 2.0 and brute.health == brute.max_health and brute.state == Brute.State.IDLE,
		"hero %s giant hp %d" % [flat(hero), brute.health])
	# Win, call the goat, lead it home, be thanked.
	var goat: Goat = level.goat
	check("goat waits until the giant is beaten", not level.goat_call.enabled)
	brute.take_hit(HitData.make(99999, Vector3.ZERO, 0.0, hero, false))
	await phys(60 * 6)
	check("giant stays down", brute.is_dead() and level.brute_beaten)
	place(hero, Vector2(goat.global_position.x + 1.5, goat.global_position.z))
	await phys(8)
	await talk()
	check("goat follows", level.goat_following)
	var problem := await walk(points([[-6, -58], [-5, -42], [-6, -28], [-9, -10], [-3, 8], [-6, 26], [2, 44], [4, 58], [15, 48], [21, 50]]))
	await phys(60 * 5)
	check("goat comes home", problem == "" and level.goat_home, "%s goat at %s" % [problem, goat.global_position])
	var shepherd: Node3D = life.get_node("Shepherd")
	place(hero, Vector2(shepherd.global_position.x, shepherd.global_position.z) + Vector2(-1.7, 0))
	await phys(8)
	# Leaving in the middle of the thanks: they are said again, and the closing words wait for them.
	await tap("interact")
	place(hero, Vector2(1, 80))
	await phys(5)
	var elder: Node3D = life.get_node("Elder")
	place(hero, Vector2(elder.global_position.x, elder.global_position.z) + Vector2(0, 1.7))
	await phys(8)
	var other := await talk()
	check("closing words don't follow another talk", other.size() > 0 and not level.ui._place.text.begins_with("That is all"), str(level.ui._place.text))
	place(hero, Vector2(shepherd.global_position.x, shepherd.global_position.z) + Vector2(-1.7, 0))
	await phys(8)
	level.ui._place.text = ""
	var thanks := await talk()
	check("shepherd gives thanks", thanks.size() == 3, str(thanks))
	check("then the closing words", level.ui._place.text.begins_with("That is all"), str(level.ui._place.text))
	await phys(8)
	check("thanks are said once", (await talk()).size() == 1)


func _fight() -> void:
	for bot in ["masher", "skilled"]:
		var wins := 0
		for i in 4:
			seed(1000 + i)
			wins += int(await _one_fight(bot))
		check("%s bot %d/4" % [bot, wins], wins == (0 if bot == "masher" else 4))


## Same bots as balance_bots.gd, walking in from the south opening.
func _one_fight(bot: String) -> bool:
	await fresh()
	place(hero, Vector2(-5, -48))
	face_to(RING)
	var died := [false]
	hero.died.connect(func() -> void: died[0] = true)
	var guarding := false
	var cooldown := 0
	for f in 60 * 120:
		await phys(1)
		for a in ["attack", "dodge", "lock_on"]:
			act(a, false)
		if died[0]:
			return false
		if brute.health <= 0:
			return true
		var dist := flat(brute).distance_to(flat(hero))
		if not hero.camera_rig.is_locked() and f % 20 == 5:
			act("lock_on")
		if dist > 1.9:
			Input.action_press("move_forward")
		else:
			Input.action_release("move_forward")
		cooldown -= 1
		if bot == "masher":
			if f % 8 == 0:
				act("attack")
			continue
		if brute.is_groggy():
			if cooldown <= 0:
				act("attack")
				cooldown = 20
			continue
		if brute.state == Brute.State.WINDUP and brute.time_to_strike() <= 0.11:
			if brute.current_attack_unblockable():
				if cooldown <= 0:
					Input.action_press("move_right")
					act("dodge")
					cooldown = 30
			elif not guarding:
				Input.action_press("guard")
				guarding = true
		elif guarding and brute.state != Brute.State.WINDUP and brute.state != Brute.State.ATTACK:
			Input.action_release("guard")
			guarding = false
		if cooldown == 0:
			Input.action_release("move_right")
		if brute.state == Brute.State.RECOVER and not guarding and cooldown <= 0 and dist < 2.6 and hero.stamina > 30.0:
			act("attack")
			cooldown = 12
	return false


## By day the ring is empty; resting at the ashes brings the night, the fires and the giant.
func _night() -> void:
	await fresh()
	level.look.set_hour(ValleyLook.Hour.DAY)
	await phys(5)
	check("by day no giant and no fire", not brute.visible and not brute.is_in_group("enemy") and not level.ring_fires[0].burning)
	place(hero, Vector2(brute._home.x, brute._home.z))
	await phys(60)
	check("one can stand where he will be", hero.health == hero.max_health and flat(hero).distance_to(Vector2(brute._home.x, brute._home.z)) < 0.5)
	level._on_conversation_ended(&"ring_ashes")
	await phys(60 * 5)
	check("after the rest it is night and he is there", level.look.hour == ValleyLook.Hour.NIGHT and brute.visible and level.ring_fires[1].burning and brute.state == Brute.State.IDLE,
		"state %s" % brute.state)
	check("the hero looks at the ring from the way in", flat(hero).distance_to(level.RING_VIEW) < 1.0, str(flat(hero)))
	brute.take_hit(HitData.make(99999, Vector3.ZERO, 0.0, hero, false))
	await phys(60 * 3)
	level.look.set_hour(ValleyLook.Hour.DAY)
	level.look.set_hour(ValleyLook.Hour.NIGHT)
	await phys(5)
	check("once beaten he stays away", brute.is_dead() and not level.ring_fires[0].burning)
