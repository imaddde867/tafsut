shader_type spatial;
render_mode blend_mix, depth_draw_always, cull_disabled, specular_schlick_ggx;
// The stream: clear and shallow, brown at the edges, the sky lying on it, white where it falls.
// Vertex color: r foam, g steepness, b 0 in the middle to 1 at the edge. Texture coordinates run with the water in meters.

uniform sampler2D screen_texture : hint_screen_texture, repeat_disable, filter_linear_mipmap;
uniform sampler2D depth_texture : hint_depth_texture, repeat_disable, filter_nearest;
uniform vec3 deep = vec3(0.030, 0.050, 0.040);
uniform vec3 murk = vec3(0.55, 0.36, 0.22);   // how strongly red, green and blue get through a meter

float hash(vec2 p) {
	p = fract(p * vec2(0.1031, 0.1030));
	p += dot(p, p.yx + 33.33);
	return fract((p.x + p.y) * p.x);
}

vec3 noise(vec2 p) {   // value and slope
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	vec2 du = 6.0 * f * (1.0 - f);
	float a = hash(i);
	float b = hash(i + vec2(1, 0));
	float c = hash(i + vec2(0, 1));
	float d = hash(i + vec2(1, 1));
	return vec3(a + (b - a) * u.x + (c - a) * u.y + (a - b - c + d) * u.x * u.y,
			du * (vec2(b - a, c - a) + (a - b - c + d) * u.yx));
}

float eye_depth(vec2 uv, mat4 unproject) {
	vec4 v = unproject * vec4(uv * 2.0 - 1.0, textureLod(depth_texture, uv, 0.0).r, 1.0);
	return -v.z / v.w;
}

void fragment() {
	float fall = COLOR.g;
	float speed = mix(0.55, 2.6, fall);
	vec2 flow = vec2(UV.x, UV.y - TIME * speed);
	vec3 a = noise(flow * vec2(2.3, 0.9) + TIME * 0.12);
	vec3 b = noise(flow * vec2(5.3, 2.7) - TIME * 0.2);
	vec3 c = noise(vec2(flow.x * 13.0, flow.y * 5.0 + TIME * 0.5));
	vec2 slope = a.yz * 0.13 + b.yz * 0.15 + c.yz * 0.07;
	slope *= mix(0.55, 2.2, fall) / (1.0 + length(VERTEX) * 0.03);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(slope.x, 0.0, slope.y, 0.0)).xyz);

	float here = -VERTEX.z;
	float straight = eye_depth(SCREEN_UV, INV_PROJECTION_MATRIX) - here;
	vec2 uv = SCREEN_UV + slope * 0.05 * clamp(straight, 0.0, 1.0);
	float depth = eye_depth(uv, INV_PROJECTION_MATRIX) - here;
	if (depth < 0.0) {
		uv = SCREEN_UV;
		depth = straight;
	}
	vec3 bed = textureLod(screen_texture, uv, 0.0).rgb;
	float through = max(depth, 0.0);
	vec3 clear = pow(murk, vec3(through * 1.9)) * 0.86;
	float froth = noise(vec2(flow.x * 4.0, flow.y * 1.6)).x * 0.6 + noise(flow * vec2(11.0, 4.0)).x * 0.4;
	float shore = smoothstep(0.10, 0.0, straight - 0.05 * froth) * 0.35;
	float white = clamp(smoothstep(1.0 - COLOR.r * 0.95, 1.25 - COLOR.r * 0.75, froth) + shore * froth, 0.0, 1.0);
	ALBEDO = mix(deep, vec3(0.78, 0.74, 0.68), white);
	EMISSION = bed * clear * (1.0 - white);
	ROUGHNESS = mix(0.12, 0.8, white);
	SPECULAR = 0.36;
	ALPHA = smoothstep(0.0, 0.035, straight);
}
