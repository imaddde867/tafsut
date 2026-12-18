class_name HitStop
extends RefCounted
## The one owner of Engine.time_scale for impact freezes: call HitStop.request(seconds).
## Several freezes can overlap (two targets hit at once, a perfect guard during a hit).
## Each request extends the freeze if it ends later; time resumes only when the LAST one ends.
## A static class rather than an autoload, so it also works in tests and tool scripts.

const FROZEN_SCALE := 0.05

static var _end_ms := 0  ## Real-time moment (ms) the current freeze should end.
static var _token := 0   ## Bumped by every request that extends the freeze; only the newest may end it.


static func request(duration: float) -> void:
	var end_ms := Time.get_ticks_msec() + int(duration * 1000.0)
	if end_ms <= _end_ms and Engine.time_scale < 1.0:
		return  # a longer freeze is already running and covers this one
	_end_ms = end_ms
	_token += 1
	var my_token := _token
	Engine.time_scale = FROZEN_SCALE
	var tree := Engine.get_main_loop() as SceneTree
	# ignore_time_scale = true, so this timer runs in real time while the game is frozen.
	await tree.create_timer(duration, true, false, true).timeout
	if my_token == _token:
		Engine.time_scale = 1.0


## Ends any freeze now (scene changes, menus).
static func clear() -> void:
	_token += 1
	_end_ms = 0
	Engine.time_scale = 1.0
