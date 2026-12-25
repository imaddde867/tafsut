shader_type spatial;
render_mode cull_disabled;
// Bushes and trees. Vertex colour: r leaf (1) or wood (0), g random per leaf, b how freely it moves,
// a how dark it is deep inside the crown. The low sun shines through the leaves.

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic;
uniform vec3 leaf_tint = vec3(1.0);
uniform vec3 leaf_tint_2 = vec3(1.25, 1.1, 0.7);   // some leaves are drier
uniform float see_through = 0.4;
uniform float sway = 0.06;                          // meters at the top, per meter of height
global uniform vec4 wind_gust;

varying float leaf;
varying float inside;
varying vec3 tone;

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
	leaf = COLOR.r;
	inside = COLOR.a;
	float own = hash(root.xz * 3.7);
	tone = mix(leaf_tint, leaf_tint_2, clamp(COLOR.g * 0.6 + own * 0.6 - 0.2, 0.0, 1.0));
	vec3 place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec2 wind = wind_gust.xy;
	float gust = noise(root.xz * 0.11 - wind * wind_gust.w * 0.55) * wind_gust.z;
	float slow = sin(TIME * 0.9 + own * 20.0) * 0.3 + gust;
	vec3 push = vec3(wind.x, 0.0, wind.y) * slow * sway * COLOR.b * COLOR.b * max(place.y - root.y, 0.0);
	push += leaf * (0.4 + gust) * 0.018 * vec3(sin(TIME * 5.1 + COLOR.g * 60.0 + place.x * 3.0), sin(TIME * 6.3 + COLOR.g * 90.0), cos(TIME * 4.7 + COLOR.g * 40.0 + place.z * 3.0));
	mat3 turn = mat3(MODEL_MATRIX);
	VERTEX += transpose(turn) * push / dot(turn[0], turn[0]);
}

void fragment() {
	vec3 color = texture(albedo_texture, UV).rgb;
	vec3 leafy = color * tone;
	color = mix(color, leafy, leaf) * mix(0.45, 1.0, inside);
	if (leaf > 0.5 && !FRONT_FACING) {
		NORMAL = -NORMAL;   // the soft crown normals are meant for both sides of a leaf
	}
	NORMAL_MAP = texture(normal_texture, UV).rgb;
	NORMAL_MAP_DEPTH = mix(1.0, 0.4, leaf);
	ALBEDO = color * (1.0 - 0.42 * leaf);
	BACKLIGHT = leafy * vec3(1.15, 1.1, 0.6) * see_through * leaf * inside;
	ROUGHNESS = mix(0.95, 0.8, leaf);
	SPECULAR = mix(0.2, 0.14, leaf);
	AO = mix(0.55, 1.0, inside);
}
