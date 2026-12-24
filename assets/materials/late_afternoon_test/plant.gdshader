shader_type spatial;
render_mode cull_disabled;
// Grass and small plants: colored by height, no two alike, lit through by the low sun,
// bent by gusts that travel over the field, and pushed aside by whoever walks through.

uniform vec3 color_a = vec3(0.46, 0.33, 0.10);
uniform vec3 color_b = vec3(0.60, 0.44, 0.16);
uniform vec3 color_tip = vec3(0.70, 0.50, 0.20);
uniform float see_through = 0.4;
uniform float bend = 0.22;          // meters a blade one meter tall leans in a gust
uniform vec2 wind = vec2(0.97, -0.24);
uniform vec3 walker = vec3(0.0, -100.0, 0.0);

varying vec3 leaf_tone;

float hash(vec2 p) {
	p = fract(p * vec2(0.1031, 0.1030));
	p += dot(p, p.yx + 33.33);
	return fract((p.x + p.y) * p.x);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	mat3 turn = mat3(MODEL_MATRIX);
	float size2 = dot(turn[0], turn[0]);
	float random = hash(root.xz * 7.3);
	vec3 base = mix(color_a, color_b, random);
	float height = max(VERTEX.y, 0.0);
	leaf_tone = mix(mix(base, vec3(0.03, 0.04, 0.012), 0.55), mix(base, color_tip, 0.5), clamp(height / 0.55, 0.0, 1.0));

	float gust = noise(root.xz * 0.11 - wind * TIME * 0.55);
	float flutter = sin(TIME * (2.6 + random * 1.6) + random * 40.0 + VERTEX.x * 9.0) * 0.18;
	vec2 lean = wind * bend * (gust * gust * 1.9 - 0.35 + flutter * (0.3 + gust));
	vec2 away = root.xz - walker.xz;
	float near = 1.0 - smoothstep(0.25, 0.95, length(away));
	lean += normalize(away + 0.001) * near * 0.55;
	float lever = height * height * (1.0 / (0.35 + height));
	vec3 push = vec3(lean.x, -dot(lean, lean) * 0.6 - near * 0.25, lean.y) * lever;
	VERTEX += (transpose(turn) * push) / size2;
	NORMAL = normalize(mix(NORMAL, transpose(turn) * vec3(0.0, 1.0, 0.0), 0.35));
}

void fragment() {
	vec3 tone = leaf_tone * vec3(1.0, 1.08, 1.0);   // gold rather than orange in this light
	ALBEDO = tone * (1.0 - see_through);
	ROUGHNESS = 0.85;
	SPECULAR = 0.12;
	BACKLIGHT = tone * see_through * 1.25;
}
