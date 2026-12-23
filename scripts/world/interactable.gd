class_name Interactable
extends Node3D
## Something the hero can use or talk to by standing close and pressing "interact".
## StoryUI shows the prompt of the nearest one; the level script decides what happens.

signal used

@export var id: StringName = &""
@export var speaker := ""              ## Name shown above the lines. Empty = plain narration.
@export var prompt := "Talk"
@export var reach := 2.6
@export var marker_height := 2.1       ## Where the prompt floats above this node.
@export_multiline var lines: PackedStringArray = []  ## What is said, if the level doesn't answer itself.
@export var enabled := true


func _ready() -> void:
	add_to_group("interactable")
