shader_type canvas_item;
// Slightly darker corners, as in the approved picture.

void fragment() {
	vec2 off = UV - 0.5;
	COLOR = vec4(0.0, 0.0, 0.0, 0.3 * clamp((off.x * off.x * 1.5 + off.y * off.y * 1.7) * 1.7, 0.0, 1.0));
}
