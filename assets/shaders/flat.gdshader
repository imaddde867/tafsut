// Flat facets with solid painted colours (stored in the vertex colours by build_first_valley.py).
// The shape comes from the facets, the mood from the light: warm sun, violet shadow, thin warm rim.
shader_type spatial;
render_mode diffuse_lambert, specular_disabled;

uniform vec3 rim_color : source_color = vec3(1.0, 0.72, 0.42);
uniform float rim = 0.12;
uniform float wind = 0.0;          // meters of sway at 1 m height
uniform float glow = 0.0;          // > 0: shines by itself (flames)
uniform float flicker = 0.0;
uniform float up_light : hint_range(0.0, 1.0) = 0.0;  // grass and flowers: lit like the ground they stand on

void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float t = TIME * 1.4 + w.x * 0.35 + w.z * 0.22;
	float gust = sin(t) * 0.6 + sin(t * 2.3 + w.z) * 0.25 + 0.3;
	float h = max(VERTEX.y, 0.0);
	VERTEX.xz += vec2(0.9, 0.4) * gust * wind * h * min(h, 1.5);
	VERTEX.y *= 1.0 + flicker * (sin(TIME * 11.0 + w.x) * 0.5 + sin(TIME * 17.3) * 0.5);
	VERTEX.xz += flicker * h * 0.25 * vec2(sin(TIME * 7.1), cos(TIME * 8.7));
}

void fragment() {
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 1.0;
	NORMAL = normalize(mix(NORMAL, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, up_light));
	float edge = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	EMISSION = rim_color * COLOR.rgb * edge * rim + COLOR.rgb * glow;
}
