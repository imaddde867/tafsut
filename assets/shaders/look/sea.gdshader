shader_type spatial;
render_mode specular_schlick_ggx;
// The ocean far to the west: a dark sheet that takes the color of the sky and glitters toward the sun.

varying vec3 place;

void vertex() {
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = place.xz * 0.05;
	vec2 slope = vec2(sin(p.x * 1.7 + p.y * 2.3 + TIME * 0.5) + sin(p.x * 4.1 - p.y * 3.1 + TIME * 0.8), cos(p.y * 2.9 - p.x * 1.1 + TIME * 0.6)) * 0.02;
	NORMAL = normalize((VIEW_MATRIX * vec4(slope.x, 1.0, slope.y, 0.0)).xyz);
	ALBEDO = vec3(0.012, 0.022, 0.028);
	ROUGHNESS = 0.32;
	SPECULAR = 0.5;
}
