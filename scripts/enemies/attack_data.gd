class_name AttackData
extends Resource
## One enemy move, made of one or more hits. Saved as .tres files so new moves and new
## enemy types are data, not code. See resources/attacks/.

@export var id: StringName = &""
@export var hits: Array[AttackHit] = []
@export var weight := 25.0            ## Relative chance among melee moves that fit the distance.
@export var min_range := 0.0
@export var max_range := 2.0
@export var recover := 0.6            ## Punish window after the last hit.
@export var unblockable := false      ## Red glow; guard does nothing.
@export var lock_at := -1.0           ## Stop tracking this many seconds before the strike; < 0 = enemy default.
@export var tracks_during_strike := true  ## Keeps turning slightly while swinging.
@export var strike_turn := -1.0       ## How strongly it turns while swinging; < 0 = enemy default.
@export var stops_on_connect := false     ## Rushing attacks stop moving once they hit.
@export var chainable := true             ## May chain into / be picked as a follow-up.

@export_group("Gap closer")
## Gap closers are picked at mid range (outside melee reach) on a cooldown, e.g. the charge.
@export var gap_closer := false
@export var pick_chance := 0.35
@export var cooldown := 5.0
@export var first_use_delay := 3.0
