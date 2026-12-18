extends CharacterBody3D
## Basic melee enemy: chases the hero, telegraphs an overhead slam, then is open to punishment.
## Reading rule for the player: glowing orange + club raised = step away or sidestep NOW.

enum State { IDLE, CHASE, WINDUP, ATTACK, RECOVER, STAGGER, DEAD }

@export var max_health := 120
@export var move_speed := 3.0       ## Slower than the hero's 5 m/s run, so you can always reposition.
@export var turn_speed := 6.0
@export var aggro_range := 14.0
@export var attack_range := 2.0
@export var windup_time := 0.65     ## Telegraph length: the hero's window to react.
@export var windup_tracking := 0.25 ## How much it keeps turning toward you during windup (0..1).
@export var active_time := 0.15
@export var recover_time := 0.9     ## Punish window after the slam.
@export var attack_damage := 15
@export var attack_knockback := 6.0
@export var stagger_time := 0.45    ## Only the hero's finisher staggers (interrupts) this enemy.
@export var knockback_friction := 14.0
@export var respawn_time := 3.0
@export var gravity := 25.0

const CLUB_REST := Vector3(-30, 0, 0)
const CLUB_RAISED := Vector3(115, 0, 0)
const CLUB_SLAM := Vector3(-75, 0, 0)

var state := State.IDLE
var health := 0
var _timer := 0.0
var _knockback := Vector3.ZERO
var _home := Vector3.ZERO
var _hit_hero := false
var _hero: Node3D
var _club_tween: Tween
var _skin: StandardMaterial3D
var _flash_material := StandardMaterial3D.new()

@onready var body: MeshInstance3D = $Body
@onready var club_pivot: Node3D = $Body/ClubPivot
@onready var attack_box: Area3D = $Body/AttackBox
@onready var label: Label3D = $HealthLabel


func _ready() -> void:
	add_to_group("enemy")
	health = max_health
	_home = global_position
	# Own copy of the material, so the telegraph glow doesn't light up every enemy at once.
	_skin = (body.mesh.material as StandardMaterial3D).duplicate()
	_skin.emission = Color(1.0, 0.45, 0.05)
	body.material_override = _skin
	_flash_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_flash_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_flash_material.albedo_color = Color(1, 1, 1, 0.85)
	club_pivot.rotation_degrees = CLUB_REST
	_update_label()


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= gravity * delta
	if _hero == null:
		_hero = get_tree().get_first_node_in_group("player") as Node3D

	var hero_ok: bool = _hero != null and not _hero.is_dead()
	var to_hero := Vector3.ZERO
	var dist := INF
	if hero_ok:
		to_hero = _hero.global_position - global_position
		to_hero.y = 0.0
		dist = to_hero.length()

	_timer -= delta
	var move := Vector3.ZERO
	match state:
		State.IDLE:
			if hero_ok and dist < aggro_range:
				_enter(State.CHASE)
		State.CHASE:
			if not hero_ok or dist > aggro_range * 1.5:
				_enter(State.IDLE)
			elif dist <= attack_range:
				_enter(State.WINDUP)
			else:
				move = to_hero.normalized() * move_speed
				_face(to_hero, delta, 1.0)
		State.WINDUP:
			_face(to_hero, delta, windup_tracking)  # mostly committed: a sidestep beats it
			_skin.emission_energy_multiplier = 4.0 * (1.0 - _timer / windup_time)
			if _timer <= 0.0:
				_enter(State.ATTACK)
		State.ATTACK:
			_check_attack_hit()
			if _timer <= 0.0:
				_enter(State.RECOVER)
		State.RECOVER, State.STAGGER:
			if _timer <= 0.0:
				_enter(State.CHASE)
		State.DEAD:
			pass

	velocity.x = move.x + _knockback.x
	velocity.z = move.z + _knockback.z
	_knockback = _knockback.move_toward(Vector3.ZERO, knockback_friction * delta)
	move_and_slide()


func _enter(new_state: State) -> void:
	state = new_state
	match new_state:
		State.WINDUP:
			_timer = windup_time
			_skin.emission_enabled = true
			_skin.emission_energy_multiplier = 0.0
			_move_club(CLUB_RAISED, windup_time * 0.8, Tween.TRANS_SINE)
		State.ATTACK:
			_timer = active_time
			_hit_hero = false
			_skin.emission_energy_multiplier = 6.0
			_move_club(CLUB_SLAM, 0.07, Tween.TRANS_QUAD)
		State.RECOVER:
			_timer = recover_time
			_skin.emission_enabled = false
			_move_club(CLUB_REST, recover_time * 0.8, Tween.TRANS_SINE)
		State.STAGGER:
			_timer = stagger_time
			_skin.emission_enabled = false
			_move_club(CLUB_REST, 0.15, Tween.TRANS_SINE)


func _move_club(pose: Vector3, time: float, trans: Tween.TransitionType) -> void:
	if _club_tween:
		_club_tween.kill()
	_club_tween = create_tween()
	_club_tween.tween_property(club_pivot, "rotation_degrees", pose, time).set_trans(trans)


func _face(dir: Vector3, delta: float, strength: float) -> void:
	if dir.length() < 0.01:
		return
	var yaw := atan2(-dir.x, -dir.z)
	body.rotation.y = lerp_angle(body.rotation.y, yaw, 1.0 - exp(-turn_speed * strength * delta))


func _check_attack_hit() -> void:
	if _hit_hero:
		return
	for target in attack_box.get_overlapping_bodies():
		if target.is_in_group("player"):
			_hit_hero = true
			var push := target.global_position - global_position
			push.y = 0.0
			target.take_hit(attack_damage, push.normalized() * attack_knockback)


func is_alive() -> bool:
	return state != State.DEAD


## Called by the hero's sword.
func take_hit(damage: int, knockback: Vector3) -> void:
	if state == State.DEAD:
		return
	health = maxi(health - damage, 0)
	_knockback = knockback
	_update_label()
	_flash()
	_squash()
	if health == 0:
		_die()
	elif knockback.length() > 5.0:
		_enter(State.STAGGER)  # the finisher interrupts even a windup
	elif state == State.IDLE:
		_enter(State.CHASE)


func _flash() -> void:
	body.material_overlay = _flash_material
	await get_tree().create_timer(0.08).timeout
	body.material_overlay = null


func _squash() -> void:
	body.scale = Vector3(1.12, 0.88, 1.12)
	create_tween().tween_property(body, "scale", Vector3.ONE, 0.18) \
		.set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)


func _die() -> void:
	state = State.DEAD
	label.text = "KO"
	collision_layer = 0
	_skin.emission_enabled = false
	_move_club(CLUB_REST, 0.2, Tween.TRANS_SINE)
	await get_tree().create_timer(0.25).timeout
	create_tween().tween_property(body, "scale", Vector3(1.0, 0.05, 1.0), 0.3)
	await get_tree().create_timer(respawn_time).timeout
	global_position = _home
	_knockback = Vector3.ZERO
	health = max_health
	collision_layer = 4
	create_tween().tween_property(body, "scale", Vector3.ONE, 0.25).set_trans(Tween.TRANS_BACK)
	_update_label()
	_enter(State.IDLE)


func _update_label() -> void:
	label.text = "%d / %d" % [health, max_health]
