extends Node3D
## The first valley: what people say, the small story of the lost goat, and the fight at the stones.
##
## The story never locks the player in: every step works in any order, and the fight can be
## skipped or left at any time.
## Period details, what is documented and what is invented: docs/levels.md.

## Name, center (x, z) and radius of the places that announce themselves.
const PLACES := [
	["The village", Vector2(0, 62), 17.0],
	["The falling water", Vector2(55, -18), 9.0],
	["The lookout", Vector2(-61, -3), 8.0],
	["The standing stones", Vector2(-6, -62), 20.0],
	["The stone that never arrived", Vector2(71, -2), 7.0],
]
const PEN := Vector3(27.0, 0, 54.0)

var brute_beaten := false
var goat_following := false
var goat_home := false
var drank := false

var _place := ""
var _met := {}  ## id -> true once someone was heard to the end.
var _thanking := false  ## The shepherd's thanks are being spoken now.

@onready var hero: Hero = $Hero
@onready var brute: Brute = $Brute
@onready var ui: StoryUI = $StoryUI
@onready var goat: Goat = $Life/LostGoat
@onready var goat_call: Interactable = $Life/LostGoat/Call
@onready var ring_smoke: GPUParticles3D = $Life/RingFire/Smoke


func _ready() -> void:
	ui.lines_for = _lines_for
	ui.conversation_ended.connect(_on_conversation_ended)
	hero.respawned.connect(_on_hero_respawned)
	brute.health_changed.connect(_on_brute_health)
	goat.mood = Goat.Mood.STAY
	goat_call.enabled = false


func _physics_process(_delta: float) -> void:
	var p := Vector2(hero.global_position.x, hero.global_position.z)
	var here := ""
	for place: Array in PLACES:
		if p.distance_to(place[1]) < place[2]:
			here = place[0]
	if here != "" and here != _place:
		ui.announce(here)
	if here != "":
		_place = here  # stays set in between, so walking in and out doesn't repeat the name
	if goat_following and Vector2(goat.global_position.x - PEN.x, goat.global_position.z - PEN.z).length() < 13.0:
		goat_following = false
		goat_home = true
		goat.settle(PEN)
		goat.home_radius = 3.0


func _on_brute_health(current: int, _maximum: int) -> void:
	if current > 0 or brute_beaten:
		return
	brute_beaten = true
	goat_call.enabled = true
	ring_smoke.emitting = false
	await get_tree().create_timer(2.0, false).timeout
	ui.announce("The stones are quiet again", 3.0)


## Falling in the fight costs the walk back, and the giant is rested when you return.
func _on_hero_respawned() -> void:
	if not brute_beaten:
		brute.reset_fight()


## Only a talk heard to the end counts, so walking away early never loses a line of the story.
func _on_conversation_ended(id: StringName) -> void:
	_met[id] = true
	if id == &"shepherd" and _thanking:
		_met[&"thanked"] = true
		ui.announce("That is all the land there is, for now. Keep wandering.", 4.5)


func _lines_for(id: StringName) -> PackedStringArray:
	var again: bool = _met.get(id, false)
	_thanking = false
	match id:
		&"shepherd":
			if goat_home:
				if not _met.has(&"thanked"):
					_thanking = true
					return [
						"There she is! Look at her, not even sorry.",
						"You went up there for one goat. I will not forget that, and neither will the others.",
						"Eat with us tonight. And when you are rested, walk west with me one day. There is smoke on the coast too."]
				return ["She has not left the fence since. She is afraid of you, I think."]
			if goat_following:
				return ["Is that her behind you? Bring her in, bring her in!"]
			if brute_beaten:
				return ["It is quiet up there. Then my goat may still be alive. Call her, she knows a kind voice."]
			if again:
				return ["The dark one. Up the stream, past the falling water. Watch the ground, the tracks are as long as my arm."]
			return [
				"Count them with me. One, two, three, four. Last night there were five.",
				"The dark one always wanders. She went up along the stream, and something walked after her. Something heavy.",
				"Look at the ground near the falling water. You will see what I mean."]
		&"elder":
			if brute_beaten:
				return ["No smoke on the hill tonight. Sit. You have earned a warm place.",
					"One day a child will ask me what happened up there. I will make you a little taller in the story."]
			if again:
				return ["Everyone who comes back from the hill comes back hungry. Go, then come and eat."]
			return [
				"You see the tall stone on the hill? My grandmother called it the peg. It holds the ground down, she said, over the one who sleeps there.",
				"Every family carried a stone to that ring. Ours leans. My grandfather never heard the end of it.",
				"For two nights there has been smoke up there. The dead do not light fires."]
		&"grinder":
			if again:
				return ["If the fight goes badly, breathe, step back, and let the big one tire himself out. It works on my husband."]
			return [
				"Barley in the morning, barley in the evening. My arms know the way without me.",
				"If you go up to the stones, drink at the falling water first. You will hear it before you see it."]
		&"watcher":
			if again:
				return ["The big one in front is the mother. She stops, they all stop."]
			return [
				"Shh. Look down there, on the plain. The grey ones.",
				"They come when the grass is high. Behind them is the sea. On clear days I see sails, traders going to the city at the river mouth.",
				"From here I also see the stones. The one up there came alone, at night. He walks in circles, like a dog that lost its house."]
		&"spring":
			hero.health = hero.max_health
			hero.stamina = hero.max_stamina
			hero.health_changed.emit(hero.health, hero.max_health)
			hero.spawn_point = Vector3(50.0, $World.height(50.0, -19.0) + 0.1, -19.0)
			drank = true
			return ["The water is cold and tastes of stone. You feel whole again.", "(Health restored. If you fall, you wake up here.)"]
		&"tracks":
			return ["Bare feet, twice as long as yours, pressed deep. They go up toward the stones.", "Between them, small hooves. Running."]
		&"lost_stone":
			return ["A standing stone, cut and roped, still lying on its rollers.", "Someone meant to bring it to the ring. The ropes are old. Nobody came back for it."]
		&"peg":
			return ["The tallest stone. One side is worn smooth, at the height of a hand."]
		&"goat":
			goat_following = true
			goat_call.enabled = false
			goat.follow_hero()
			return ["The dark goat looks at you, thinks about it, and comes."]
	return []
