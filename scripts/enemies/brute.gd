class_name Brute
extends EnemyBase
## The Brute: melee enemy with a small moveset, Lies of P style.
##
## Reading rules for the player:
##   ORANGE glow = blockable. Guard it, perfect-guard it, or dodge it.
##   RED glow    = unblockable. Guarding does nothing: dodge or get out of the way.
##   The glow is brightest right before the hit lands, so watch the glow, not the club.
##
## Poise: hits and perfect guards fill a poise meter (yellow bar). When it fills, the brute
## goes GROGGY and can take a Fatal Attack. Normal hits never interrupt its attacks.
##
## Its moves are data: AttackData resources in resources/attacks/brute/, assigned to
## `moveset` in brute.tscn. A new enemy type can reuse this script with a different moveset.

enum State { IDLE, CHASE, WINDUP, ATTACK, RECOVER, GROGGY, DOWN, DEAD }

@export var move_speed := 4.2       ## Still a bit slower than the hero's 5 m/s run.
@export var turn_speed := 6.0
@export var aggro_range := 16.0
@export var leash_factor := 1.5     ## Gives up the chase beyond aggro_range * this.
@export var returns_home := false   ## After giving up a chase it walks back to where it started, and heals.
@export var melee_reach := 3.4      ## Normal moves are only picked inside this distance.
@export var windup_tracking := 1.6  ## Turn strength while winding up: it follows you, a step aside is not enough.
@export var commit_time := 0.15     ## Last seconds of a windup where it stops turning (your dodge/guard window).
@export var strike_tracking := 0.35 ## Slight turning during the swing itself.
@export var timing_jitter := 0.15   ## Windups vary +/- this fraction, so you can't count a rhythm.
@export var follow_up_chance := 0.35 ## Chance to chain straight into another attack instead of recovering.
@export var follow_up_range := 3.8   ## Only chains if the hero is still this close.
@export var stalk_chance := 0.4     ## Chance to circle you for a moment after recovering.
@export var stalk_from := 2.3       ## While circling you it still strikes when you come closer than this.
@export var stalk_keep := 4.2       ## Circling distance.
@export var retaliate_hits := 3     ## Take this many hits in quick succession while not attacking...
@export var retaliate_window := 1.3 ## ...within this many seconds, and it snaps back with a fast jab.
@export var retaliate_windup := 0.22

@export var signs_height := 5.7     ## Where the bars float when there is room.

@export_group("Moveset")
@export var moveset: Array[AttackData] = []
@export var retaliate_attack: AttackData  ## The fast anti-mash move (the jab).

@export_group("Poise")
@export var max_poise := 100.0
@export var poise_decay := 12.0        ## Per second, after the delay.
@export var poise_decay_delay := 2.5   ## Keep up the pressure or it drains.
@export var groggy_time := 3.0         ## Window to land the Fatal Attack.
@export var down_time := 1.6           ## Time on the ground after a Fatal Attack.

const CLUB_REST := Vector3(-30, 0, 0)
const ORANGE := Color(1.0, 0.45, 0.05)
const RED := Color(1.0, 0.05, 0.02)
const PATH_KEEP := 1.0  ## Seconds a path is followed at most before looking for a new one.

var state := State.IDLE
var poise := 0.0
var _poise_timer := 0.0
var _timer := 0.0
var _hit_hero := false
var _aim_lost := false     ## The hero rolled during a charge: it runs straight on from there.
var _hero: Combatant
var _club_tween: Tween
var _skin: StandardMaterial3D
var _poise_fill: MeshInstance3D
var _poise_bg: MeshInstance3D
var _health_fill: MeshInstance3D  ## Only when show_numbers is off.
var _health_bg: MeshInstance3D
var _fatal_label: Label3D
var _signs := Node3D.new()        ## Bars and prompt. Over his head, or lower when the head is out of the picture.

var _attack: AttackData
var _hit_index := 0
var _last_attack: AttackData
var _ready_at := {}           ## AttackData -> game clock time it may be used again (cooldowns).
var _clock := 0.0
var _decide_timer := 0.0
var _windup_total := 1.0   ## This windup's actual length (after random jitter).
var _stalk_timer := 0.0
var _stalk_dir := 1.0
var _recent_hits: Array[float] = []
var _path := PackedVector3Array()  ## Corners still to walk around on the way to _path_goal.
var _path_goal := Vector3.INF
var _path_timer := 0.0

@onready var club_pivot: Node3D = $Pivot/Visual/ClubPivot
@onready var attack_box: Area3D = $Pivot/AttackBox


func _ready() -> void:
	super()
	# Own copy of the material, so the telegraph glow doesn't light up every enemy at once.
	_skin = (mesh.mesh.material as StandardMaterial3D).duplicate()
	mesh.material_override = _skin
	club_pivot.rotation_degrees = CLUB_REST
	attack_box.scale = Vector3.ONE / size   # its shape is in real metres
	_build_poise_ui()
	for a in moveset:
		if a.cooldown > 0.0:
			_ready_at[a] = a.first_use_delay


func _process(_delta: float) -> void:
	var camera := get_viewport().get_camera_3d()
	if camera == null or not is_hunting():
		return
	var at := get_global_transform_interpolated().origin
	var high := signs_height
	if not camera.is_position_behind(at + Vector3.UP * 1.5):
		var edge := get_viewport().get_visible_rect().size.y * 0.09
		while high > 1.5 and camera.unproject_position(at + Vector3.UP * (high + 0.5)).y < edge:
			high -= 0.1
	var far := camera.global_position.distance_to(at + Vector3.UP * high)
	_signs.position = Vector3.UP * high
	_signs.scale = Vector3.ONE * clampf(far / 4.5, 0.8, 2.5)


## Seconds until the current windup strikes (0 outside a windup). Used by tests and bots.
func time_to_strike() -> float:
	return maxf(_timer, 0.0) if state == State.WINDUP else 0.0


func current_attack_unblockable() -> bool:
	return _attack != null and _attack.unblockable


func is_alive() -> bool:
	return state != State.DEAD


func is_hunting() -> bool:
	return state != State.IDLE and state != State.DEAD


func is_groggy() -> bool:
	return state == State.GROGGY


## Which hero to fight. A level or encounter manager can set this; otherwise it finds the player.
func set_target(hero: Combatant) -> void:
	_hero = hero


func _think(delta: float) -> Vector3:
	_clock += delta
	if not is_instance_valid(_hero):
		_hero = get_tree().get_first_node_in_group("player") as Combatant

	var hero_ok := is_instance_valid(_hero) and _hero.is_alive()
	var to_hero := Vector3.ZERO
	var dist := INF
	if hero_ok:
		to_hero = _hero.global_position - global_position
		to_hero.y = 0.0
		dist = to_hero.length()

	_timer -= delta
	_update_poise(delta)
	var move := Vector3.ZERO
	match state:
		State.IDLE:
			if hero_ok and dist < aggro_range:
				_enter(State.CHASE)
			elif returns_home:
				move = _walk_home(delta)
		State.CHASE:
			if not hero_ok or dist > aggro_range * leash_factor:
				_enter(State.IDLE)
			else:
				_face(to_hero, delta, 1.0)
				_stalk_timer -= delta
				var choice: AttackData = null if (_stalk_timer > 0.0 and dist > stalk_from) else _choose_attack(dist, delta)
				if choice:
					_stalk_timer = 0.0
					_start_attack(choice)
				elif _stalk_timer > 0.0:
					# Circle the hero at a menacing distance, then come in when you least expect it.
					var side := to_hero.normalized().cross(Vector3.UP) * _stalk_dir
					var keep := 0.0 if dist > stalk_keep else -0.5
					move = (side + to_hero.normalized() * keep).normalized() * move_speed * 0.6
				else:
					move = _way_to(_hero.global_position, delta) * move_speed
		State.WINDUP:
			# Follows you through the windup, commits only at the very end: reading the glow and
			# reacting at the right moment is what beats it, not drifting a step to the side.
			var lock_at := _attack.lock_at if _attack.lock_at >= 0.0 else commit_time
			var tracking := 0.0 if _timer < lock_at else windup_tracking
			_face(to_hero, delta, tracking)
			_skin.emission_energy_multiplier = 4.0 * clampf(1.0 - _timer / _windup_total, 0.0, 1.0)
			if _timer <= 0.0:
				_enter(State.ATTACK)
		State.ATTACK:
			if _attack.gap_closer and hero_ok and _hero.is_dodging():
				_aim_lost = true
			if _attack.tracks_during_strike and not _aim_lost:
				_face(to_hero, delta, _attack.strike_turn if _attack.strike_turn >= 0.0 else strike_tracking)
			move = _facing() * _current_hit().lunge
			_check_attack_hit()
			if _timer <= 0.0:
				_hit_index += 1
				if _hit_index < _attack.hits.size():
					_enter(State.WINDUP)  # next hit of the combo
				elif dist <= follow_up_range and randf() < follow_up_chance and _attack.chainable:
					_follow_up()  # no breather: straight into another attack
				else:
					_enter(State.RECOVER)
		State.RECOVER:
			if _timer <= 0.0:
				_enter(State.CHASE)
				if randf() < stalk_chance:
					_stalk_timer = randf_range(0.5, 1.2)
					_stalk_dir = 1.0 if randf() < 0.5 else -1.0
		State.GROGGY:
			if _timer <= 0.0:
				_recover_from_groggy()
		State.DOWN:
			if _timer <= 0.0:
				create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(visual, "rotation:x", 0.0, 0.35).set_trans(Tween.TRANS_BACK)
				_enter(State.CHASE)
		State.DEAD:
			pass
	return move


## Direction to walk in to reach a place. Uses the level's navigation mesh to go around obstacles;
## with a clear line, or in a level without one, that is simply straight ahead.
func _way_to(goal: Vector3, delta: float) -> Vector3:
	_path_timer -= delta
	# A moving hero needs a fresh path several times per second. A goal that stays put does not, and
	# asking again too soon lets him waver on the spot between two ways that are equally long.
	if _path_timer <= 0.0 or (_path_timer <= PATH_KEEP - 0.15 and goal.distance_to(_path_goal) > 0.5):
		_path_timer = PATH_KEEP
		_path_goal = goal
		_path.clear()
		var map := get_world_3d().navigation_map
		if not NavigationServer3D.map_get_regions(map).is_empty() and NavigationServer3D.map_get_iteration_id(map) > 0:
			var path := NavigationServer3D.map_get_path(map, global_position, goal, true)
			_path = path.slice(1, -1)  # the last leg is walked straight at the goal
		else:
			_path_timer = 0.15  # the map may still be loading
	var next := goal
	while not _path.is_empty():
		var step := _path[0] - global_position
		step.y = 0.0
		if step.length() > 0.3:  # closer than that he has rounded the corner
			next = _path[0]
			break
		_path.remove_at(0)
	var way := next - global_position
	way.y = 0.0
	return way.normalized()


func _walk_home(delta: float) -> Vector3:
	var to := _home - global_position
	to.y = 0.0
	if to.length() < 0.6:
		if health < max_health:
			health = max_health
			poise = 0.0
			_update_label()
			health_changed.emit(health, max_health)
		return Vector3.ZERO
	var way := _way_to(_home, delta)
	_face(way, delta, 0.6)
	return way * move_speed * 0.5


## Picks an attack that fits the distance. Close: weighted random among melee moves, never
## the same one twice in a row. Mid range: sometimes a gap closer (on a cooldown).
func _choose_attack(dist: float, delta: float) -> AttackData:
	_decide_timer -= delta
	if dist > melee_reach and _decide_timer > 0.0:
		return null
	if dist > melee_reach:
		_decide_timer = 0.5  # don't re-roll the gap closer every frame
	if is_walled_off_from(_hero):
		return null  # a swing would only hit the stone: walk around it first
	var options: Array[AttackData] = []
	var weights: Array[float] = []
	for a in moveset:
		if dist < a.min_range or dist > a.max_range:
			continue
		if a.gap_closer:
			if _clock < _ready_at.get(a, 0.0) or randf() > a.pick_chance:
				continue
			return a
		if dist > melee_reach:
			continue  # melee moves only once actually in reach
		options.append(a)
		weights.append(a.weight * (0.25 if a == _last_attack else 1.0))
	if options.is_empty():
		return null
	var total := 0.0
	for w in weights:
		total += w
	var roll := randf() * total
	for i in options.size():
		roll -= weights[i]
		if roll <= 0.0:
			return options[i]
	return options[-1]


func _start_attack(attack: AttackData) -> void:
	_attack = attack
	_last_attack = attack
	_hit_index = 0
	if attack.cooldown > 0.0:
		_ready_at[attack] = _clock + attack.cooldown
	_skin.emission = RED if attack.unblockable else ORANGE
	_enter(State.WINDUP)


## Chains a new attack right after the last one, with a short pause so it stays readable.
func _follow_up() -> void:
	var options: Array[AttackData] = []
	for a in moveset:
		if a.chainable and not a.gap_closer and a != _attack:
			options.append(a)
	if options.is_empty():
		_enter(State.RECOVER)
		return
	_start_attack(options[randi() % options.size()])
	_timer += 0.12  # tiny breather on the new windup
	_windup_total = _timer  # keep the glow ramp in sync with the longer windup


func _current_hit() -> AttackHit:
	return _attack.hits[_hit_index]


func _enter(new_state: State) -> void:
	state = new_state
	if new_state != State.GROGGY:
		_fatal_label.visible = false  # the FATAL prompt only exists while groggy
	match new_state:
		State.CHASE, State.IDLE:
			_attack = null
			_path_timer = 0.0  # he may stand somewhere else now
		State.WINDUP:
			var hit := _current_hit()
			if hit.windup_max > 0.0:
				_timer = randf_range(hit.windup_min, hit.windup_max)
			else:
				_timer = hit.windup * randf_range(1.0 - timing_jitter, 1.0 + timing_jitter)
			_windup_total = _timer
			_skin.emission_enabled = true
			_skin.emission_energy_multiplier = 0.0
			var raise_time := hit.raise_time if hit.raise_time >= 0.0 else hit.windup * 0.8
			_move_club(hit.raise, raise_time, Tween.TRANS_SINE)
		State.ATTACK:
			var hit := _current_hit()
			_timer = hit.active
			_hit_hero = false
			_aim_lost = false
			_skin.emission_energy_multiplier = 6.0
			_move_club(hit.strike, minf(0.08, hit.active), Tween.TRANS_QUAD)
		State.RECOVER:
			_timer = _attack.recover
			_skin.emission_enabled = false
			_move_club(CLUB_REST, _timer * 0.8, Tween.TRANS_SINE)
		State.GROGGY:
			_timer = groggy_time
			_skin.emission_enabled = false
			_recent_hits.clear()  # hits on a helpless enemy must not trigger a retaliation later
			_move_club(Vector3(-85, 0, 0), 0.2, Tween.TRANS_SINE)  # club hangs limp
			create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(visual, "rotation:x", -0.45, 0.25)  # slumps forward
			_fatal_label.visible = true
		State.DOWN:
			_timer = down_time
			_recent_hits.clear()
			_skin.emission_enabled = false
			create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(visual, "rotation:x", 1.35, 0.2)  # knocked onto its back
		State.DEAD:
			_skin.emission_enabled = false
			_move_club(CLUB_REST, 0.2, Tween.TRANS_SINE)


func _move_club(pose: Vector3, time: float, trans: Tween.TransitionType) -> void:
	if _club_tween:
		_club_tween.kill()
	_club_tween = create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS)
	_club_tween.tween_property(club_pivot, "rotation_degrees", pose, time).set_trans(trans)


func _face(dir: Vector3, delta: float, strength: float) -> void:
	if dir.length() < 0.01 or strength <= 0.0:
		return
	var yaw := atan2(-dir.x, -dir.z)
	pivot.rotation.y = lerp_angle(pivot.rotation.y, yaw, 1.0 - exp(-turn_speed * strength * delta))


func _facing() -> Vector3:
	return -pivot.global_transform.basis.z.normalized()


func _check_attack_hit() -> void:
	if _hit_hero:
		return
	var hit := _current_hit()
	for body in attack_box.get_overlapping_bodies():
		var target := body as Combatant
		if target == null or not target.is_in_group("player") or is_walled_off_from(target):
			continue
		_hit_hero = true
		var push := target.global_position - global_position
		push.y = 0.0
		target.take_hit(HitData.make(hit.damage, push.normalized() * hit.knockback, 0.0, self, _attack.unblockable))
		if _attack.stops_on_connect:
			_timer = minf(_timer, 0.05)  # stop rushing once it connects


# --- Taking damage ------------------------------------------------------------------------

## Hits never interrupt its attacks (poise does that). They push it, fill poise and can
## provoke the anti-mash jab.
func take_hit(hit: HitData) -> void:
	if state == State.DEAD:
		return
	health = maxi(health - hit.damage, 0)
	_knockback = hit.knockback if state != State.GROGGY else hit.knockback * 0.3
	_update_label()
	health_changed.emit(health, max_health)
	_flash()
	_squash()
	if health == 0:
		_die()
		return
	apply_poise(hit.poise)
	if state == State.IDLE:
		_enter(State.CHASE)
	_maybe_retaliate()


## Anti-mash: being chipped repeatedly while it isn't attacking triggers a fast jab that
## cuts through its own recovery. Two or three clean hits are safe; greed is not.
func _maybe_retaliate() -> void:
	_recent_hits.append(_clock)
	while not _recent_hits.is_empty() and _clock - _recent_hits[0] > retaliate_window:
		_recent_hits.pop_front()
	if _recent_hits.size() >= retaliate_hits and state in [State.CHASE, State.RECOVER] and retaliate_attack:
		_recent_hits.clear()
		_start_attack(retaliate_attack)
		_timer = retaliate_windup  # faster than its normal windup
		_windup_total = _timer


## Also called by the hero's perfect guard.
func apply_poise(amount: float) -> void:
	if state in [State.DEAD, State.GROGGY, State.DOWN]:
		return
	poise = minf(poise + amount, max_poise)
	_poise_timer = poise_decay_delay
	if poise >= max_poise:
		_enter(State.GROGGY)


## The Fatal Attack: big damage, knocks it down, resets poise.
func take_fatal(damage: int, knockback: Vector3) -> void:
	if state == State.DEAD:
		return
	health = maxi(health - damage, 0)
	poise = 0.0
	_knockback = knockback
	_update_label()
	health_changed.emit(health, max_health)
	_flash()
	if health == 0:
		_die()
		return
	_enter(State.DOWN)


func _recover_from_groggy() -> void:
	poise = 0.0
	create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(visual, "rotation:x", 0.0, 0.25)
	_enter(State.CHASE)


func _update_poise(delta: float) -> void:
	_poise_timer -= delta
	if _poise_timer <= 0.0 and state != State.GROGGY:
		poise = maxf(poise - poise_decay * delta, 0.0)
	var ratio := poise / max_poise if state != State.GROGGY else 1.0
	_poise_fill.scale.x = maxf(ratio, 0.001)
	_poise_bg.visible = state != State.DEAD and (poise > 0.0 or state == State.GROGGY)
	_poise_fill.visible = _poise_bg.visible
	_health_fill.scale.x = maxf(float(health) / max_health, 0.001)
	_health_bg.visible = not show_numbers and is_hunting()
	_health_fill.visible = _health_bg.visible


func _on_died() -> void:
	poise = 0.0
	_enter(State.DEAD)


func _on_respawned() -> void:
	_recent_hits.clear()
	poise = 0.0
	_poise_timer = 0.0
	_stalk_timer = 0.0
	_skin.emission_enabled = false
	_move_club(CLUB_REST, 0.2, Tween.TRANS_SINE)
	_enter(State.IDLE)


## Poise bar (yellow, under the HP numbers) and the FATAL prompt, built in code.
func _build_poise_ui() -> void:
	add_child(_signs)
	_poise_bg = _make_bar(Color(0, 0, 0, 0.6), 0)
	_poise_fill = _make_bar(Color(1.0, 0.8, 0.15), 1)
	_health_bg = _make_bar(Color(0, 0, 0, 0.6), 0)
	_health_fill = _make_bar(Color(0.8, 0.15, 0.1), 1)
	for bar: MeshInstance3D in [_health_bg, _health_fill]:
		bar.position.y += 0.12
	_fatal_label = Label3D.new()
	_fatal_label.text = "FATAL"
	_fatal_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_fatal_label.no_depth_test = true
	_fatal_label.font_size = 64
	_fatal_label.outline_size = 14
	_fatal_label.modulate = Color(1.0, 0.25, 0.15)
	_fatal_label.position = Vector3(0, 0.7, 0)
	_fatal_label.visible = false
	_signs.add_child(_fatal_label)


func _make_bar(color: Color, priority: int) -> MeshInstance3D:
	var q := QuadMesh.new()
	q.size = Vector2(1.0, 0.07)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.billboard_keep_scale = true
	m.no_depth_test = true
	m.render_priority = priority
	m.albedo_color = color
	q.material = m
	var mi := MeshInstance3D.new()
	mi.mesh = q
	mi.position = Vector3.ZERO
	mi.visible = false
	_signs.add_child(mi)
	return mi
