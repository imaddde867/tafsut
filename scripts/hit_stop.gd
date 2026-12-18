extends Node
## Autoload "HitStop": the one owner of Engine.time_scale for impact freezes.
## Several freezes can overlap (two targets hit at once, a perfect guard during a hit).
## Each request extends the freeze if it ends later; time resumes only when the LAST one ends.

const FROZEN_SCALE := 0.05

var _end_ms := 0  ## Real-time moment (ms) the current freeze should end.
var _token := 0   ## Bumped by every request that extends the freeze; only the newest may end it.


func request(duration: float) -> void:
	var end_ms := Time.get_ticks_msec() + int(duration * 1000.0)
	if end_ms <= _end_ms:
		return  # a longer freeze is already running and covers this one
	_end_ms = end_ms
	_token += 1
	var my_token := _token
	Engine.time_scale = FROZEN_SCALE
	# ignore_time_scale = true, so this timer runs in real time while the game is frozen.
	await get_tree().create_timer(duration, true, false, true).timeout
	if my_token == _token:
		Engine.time_scale = 1.0


func _exit_tree() -> void:
	Engine.time_scale = 1.0  # never leave the game stuck in slow motion
