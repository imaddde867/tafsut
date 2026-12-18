class_name AttackHit
extends Resource
## One swing of an enemy attack: telegraph (windup), hit window (active), poses and damage.

@export var windup := 0.5             ## Telegraph length (randomized by the enemy's timing jitter).
@export var windup_min := 0.0         ## If max > 0: windup is random in [min, max] instead (delayed attacks).
@export var windup_max := 0.0
@export var raise_time := -1.0        ## Seconds to raise the weapon; < 0 = 80% of windup.
@export var raise := Vector3.ZERO     ## Weapon pose (degrees) at the top of the windup.
@export var strike := Vector3.ZERO    ## Weapon pose (degrees) at the end of the swing.
@export var active := 0.15            ## Seconds the swing can hit.
@export var damage := 10
@export var knockback := 4.0          ## Push speed (m/s) on the hero.
@export var lunge := 0.0              ## Forward speed (m/s) during the active window.
