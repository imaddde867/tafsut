extends FightSounds
## The Brute: heavy steps, a short grunt before orange attacks, a long roar before red ones,
## the club through the air and on the ground.

const STEP := 1.15  ## Meters between footfalls.

var _brute: Brute
var _state := Brute.State.IDLE
var _walked := 0.0


func _ready() -> void:
	_brute = get_parent() as Brute
	_add("thud", 3, -6.0)
	_add("grunt", 2, -2.0)
	for s: String in ["roar", "swing_club", "slam", "groan", "fall"]:
		_add(s)


func _physics_process(delta: float) -> void:
	if _brute.is_on_floor():
		_walked += Vector2(_brute.velocity.x, _brute.velocity.z).length() * delta
	if _walked > STEP:
		_walked = 0.0
		_play("thud")
	if _brute.state == _state:
		return
	_state = _brute.state
	match _state:
		Brute.State.WINDUP:
			_play("roar" if _brute.current_attack_unblockable() else "grunt")
		Brute.State.ATTACK:
			_play("swing_club")
			if _brute._current_hit().strike.x < -60.0:  # overhead: the club ends on the ground
				await get_tree().create_timer(0.07, false, true).timeout
				_play("slam")
		Brute.State.GROGGY:
			_play("groan")
		Brute.State.DOWN:
			_play("fall")
		Brute.State.DEAD:
			_play("groan")
			await get_tree().create_timer(0.75, false, true).timeout
			_play("fall")
