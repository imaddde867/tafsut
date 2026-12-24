shader_type spatial;
// Dry grass soil and a trodden path from photographed ground, mixed by the red vertex color.
// Far land has no texture detail to see, so it gets large patches of color instead.

uniform bool far_land = false;
uniform sampler2D path_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D path_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;

varying vec3 place;
varying vec3 up;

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

float layers(vec2 p) {
	float sum = 0.0;
	float size = 0.5;
	for (int i = 0; i < 5; i++) {
		sum += noise(p) * size;
		p = p * 2.03 + 17.0;
		size *= 0.52;
	}
	return sum;
}

void vertex() {
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	up = NORMAL;
}

void fragment() {
	vec3 bump = vec3(0.0);
	if (far_land) {
		float n = layers(place.xz * 0.03);
		vec3 color = mix(vec3(0.10, 0.115, 0.04), vec3(0.23, 0.20, 0.075), smoothstep(0.36, 0.48, n));
		color = mix(color, vec3(0.32, 0.24, 0.105), smoothstep(0.48, 0.56, n));
		color = mix(color, vec3(0.13, 0.13, 0.05), smoothstep(0.56, 0.68, n));
		ALBEDO = mix(vec3(0.27, 0.23, 0.18), color, smoothstep(0.72, 0.93, up.y));
	} else {
		float path = smoothstep(0.38, 0.62, COLOR.r + noise(place.xz * 2.2) - 0.5);
		vec3 grass = texture(grass_albedo, place.xz * 0.38).rgb * vec3(1.0, 0.86, 0.62);
		vec3 trail = texture(path_albedo, place.xz * 0.42).rgb * vec3(1.12, 1.0, 0.84);
		ALBEDO = mix(grass, trail, path) * mix(0.55, 1.15, smoothstep(0.35, 0.65, layers(place.xz * 0.5)));
		vec2 slope = mix(texture(grass_normal, place.xz * 0.38).xy, texture(path_normal, place.xz * 0.42).xy, path) * 2.0 - 1.0;
		bump = vec3(slope.x, 0.0, -slope.y);
	}
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(up + bump), 0.0)).xyz);
	ROUGHNESS = 0.95;
	SPECULAR = 0.25;
}
