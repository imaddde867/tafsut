extends AudioStreamPlayer3D
## Plays its sound in a seamless loop.


func _ready() -> void:
	var s := stream as AudioStreamWAV
	s.loop_mode = AudioStreamWAV.LOOP_FORWARD
	s.loop_begin = 0
	s.loop_end = int(s.get_length() * s.mix_rate)
	play()
