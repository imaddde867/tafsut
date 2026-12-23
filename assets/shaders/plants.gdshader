// Grass and leaves: gentle wind sway plus light glowing through the blades.
// COLOR.r = tint, COLOR.g = darkening toward the root, COLOR.b = how much the wind moves this point.
shader_type spatial;
render_mode cull_disabled, diffuse_lambert_wrap;

uniform vec3 color_a : source_color = vec3(0.5, 0.45, 0.28);
uniform vec3 color_b : source_color = vec3(0.38, 0.42, 0.24);
uniform vec3 translucency : source_color = vec3(0.25, 0.22, 0.1);
uniform float wind_strength = 0.06;
uniform float wind_speed = 1.3;

void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float gust = sin(TIME * wind_speed + w.x * 0.55 + w.z * 0.35) * 0.7 + sin(TIME * wind_speed * 2.7 + w.x * 1.9 - w.z * 1.3) * 0.3;
	VERTEX.xz += vec2(0.9, 0.45) * (gust + 0.35) * wind_strength * COLOR.b;
}

void fragment() {
	NORMAL = normalize(NORMAL * (FRONT_FACING ? 1.0 : -1.0)); // undo the automatic back-face flip
	ALBEDO = mix(color_a, color_b, COLOR.r) * COLOR.g;
	BACKLIGHT = translucency * COLOR.g;
	ROUGHNESS = 0.9;
	SPECULAR = 0.15;
}
