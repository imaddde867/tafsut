// Evening sky in the colours of the concept board: blue overhead, peach and gold toward the sun,
// with a few flat cloud bands.
shader_type sky;

uniform vec3 top : source_color = vec3(0.17, 0.3, 0.52);
uniform vec3 middle : source_color = vec3(0.52, 0.58, 0.74);
uniform vec3 horizon : source_color = vec3(0.93, 0.72, 0.6);
uniform vec3 near_sun : source_color = vec3(1.0, 0.8, 0.47);
uniform vec3 below : source_color = vec3(0.6, 0.45, 0.42);
uniform vec3 cloud : source_color = vec3(1.0, 0.84, 0.72);

float hash(vec2 p) {  // whole-number hash: the usual sin() one tears along cell borders
	uvec2 q = uvec2(ivec2(floor(p + 0.5)) + 32768);
	uint n = q.x * 1597334677u ^ q.y * 3812015801u;
	n = (n ^ (n >> 15u)) * 2246822519u;
	return float((n ^ (n >> 13u)) & 0xffffu) / 65535.0;
}
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void sky() {
	vec3 d = normalize(EYEDIR);
	float s = LIGHT0_ENABLED ? max(dot(normalize(vec3(d.x, 0.0, d.z) + 1e-4), normalize(vec3(LIGHT0_DIRECTION.x, 0.0, LIGHT0_DIRECTION.z))), 0.0) : 0.0;
	float y = max(d.y, 0.0);
	vec3 low = mix(horizon, near_sun, pow(s, 3.0));
	vec3 col = mix(low, middle, smoothstep(0.0, 0.26 + 0.08 * s, y));
	col = mix(col, top, smoothstep(0.16, 0.75, y));
	if (d.y > 0.01) {  // long soft bands, low over the horizon
		// A flat layer overhead, seen in perspective, stretched along the wind.
		vec2 p = d.xz / (d.y + 0.22) * vec2(0.9, 2.3) + TIME * vec2(0.006, 0.0);
		float n = noise(p) * 0.62 + noise(p * 2.7 + 11.0) * 0.26 + noise(p * 6.1 + 4.0) * 0.12;
		float c = smoothstep(0.55, 0.62, n) * 0.45 + smoothstep(0.64, 0.7, n) * 0.4;
		c *= smoothstep(0.02, 0.1, d.y) * smoothstep(0.75, 0.3, d.y);
		col = mix(col, mix(cloud, near_sun, 0.5 * s), c * 0.8);
	}
	if (LIGHT0_ENABLED) {
		float a = dot(d, LIGHT0_DIRECTION);
		col = mix(col, near_sun * 1.1, pow(max(a, 0.0), 24.0) * 0.55);
		col = mix(col, vec3(1.0, 0.95, 0.8) * 1.6, smoothstep(0.9988, 0.9991, a));
	}
	COLOR = mix(col, below, smoothstep(0.0, -0.12, d.y));
}
