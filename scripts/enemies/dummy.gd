class_name Dummy
extends EnemyBase
## Training dummy: takes hits, flashes, gets knocked back, falls over at 0 HP and respawns.


func take_hit(hit: HitData) -> void:
	if not is_alive():
		return
	health = maxi(health - hit.damage, 0)
	_knockback = hit.knockback
	if hit.knockback.length() > 5.0:
		velocity.y = 3.0  # heavy hits pop the target slightly off the ground
	_update_label()
	health_changed.emit(health, max_health)
	_flash()
	_squash()
	if health == 0:
		_die()
