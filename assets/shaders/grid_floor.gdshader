// Ground with a 1 m grid and a stronger line every 5 m, so distances and speed are readable.
shader_type spatial;

uniform vec3 base_color : source_color = vec3(0.76, 0.62, 0.42);
uniform vec3 line_color : source_color = vec3(0.45, 0.34, 0.22);
uniform float minor_width = 0.02;
uniform float major_width = 0.05;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float grid(vec2 p, float spacing, float width) {
	vec2 g = abs(fract(p / spacing + 0.5) - 0.5) * spacing;
	float d = min(g.x, g.y);
	float aa = fwidth(d);
	return 1.0 - smoothstep(width * 0.5 - aa, width * 0.5 + aa, d);
}

void fragment() {
	float minor = grid(world_pos.xz, 1.0, minor_width);
	float major = grid(world_pos.xz, 5.0, major_width);
	float line = max(minor * 0.5, major);
	ALBEDO = mix(base_color, line_color, line);
	ROUGHNESS = 0.95;
}
