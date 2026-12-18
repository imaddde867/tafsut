class_name HitData
extends RefCounted
## One hit, passed to Combatant.take_hit(). Adding a field here (element, bleed, ...) never
## changes any function signature.

var damage := 0
var knockback := Vector3.ZERO   ## Push velocity (m/s) applied to the target.
var poise := 0.0                ## Poise damage (fills the target's groggy meter).
var attacker: Node3D            ## Who hit. Perfect guards send poise back to this node.
var unblockable := false        ## Red attacks: guard does nothing, only a dodge works.


static func make(p_damage: int, p_knockback: Vector3, p_poise := 0.0, p_attacker: Node3D = null,
		p_unblockable := false) -> HitData:
	var h := HitData.new()
	h.damage = p_damage
	h.knockback = p_knockback
	h.poise = p_poise
	h.attacker = p_attacker
	h.unblockable = p_unblockable
	return h
