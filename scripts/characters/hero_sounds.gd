extends FightSounds
## Swings, hits, blocks, perfect guards, rolls and falls of the player.

var _hero: Hero
var _health := 0
var _was_active := false
var _was_rolling := false
var _hits := 0
var _stage := 0


func _ready() -> void:
	_hero = get_parent() as Hero
	_add("swing", 3, -5.0)
	_add("hit", 3)
	for s: String in ["hit_heavy", "block", "perfect", "break", "hurt", "fatal", "fall"]:
		_add(s)
	_add("roll", 1, -5.0)
	_health = _hero.max_health
	_hero.health_changed.connect(_on_health)
	_hero.popup.connect(_on_popup)
	_hero.died.connect(func() -> void: _play("fall"))


func _physics_process(_delta: float) -> void:
	var active := _hero._in_hit_window()
	if active and not _was_active:
		_play("swing")
	_was_active = active
	var hits := _hero._hit_this_swing.size()
	if hits > _hits:
		_play("hit_heavy" if _hero._combo_index == 2 else "hit")
	_hits = hits
	var rolling := _hero.state == Hero.State.DODGE
	if rolling and not _was_rolling:
		_play("roll")
	_was_rolling = rolling
	var stage := _hero._fatal_stage if _hero.state == Hero.State.FATAL else 0
	if stage == 1 and _stage == 0:
		_play("swing")
	_stage = stage


func _on_health(current: int, _maximum: int) -> void:
	if current < _health and current > 0:
		_play("block" if _hero.state == Hero.State.GUARD else "hurt")
	_health = current


func _on_popup(text: String) -> void:
	match text:
		"Perfect Guard":
			_play("perfect")
		"Guard Broken":
			_play("break")
		"Fatal Attack":
			_play("fatal")
