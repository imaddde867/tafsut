// The stream: clear, flat-coloured water with drifting light streaks and foam where it is shallow
// or falling. COLOR.r = foam at the fall, COLOR.g = 0..1 along the stream.
shader_type spatial;
render_mode blend_mix, cull_disabled, diffuse_lambert;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform vec3 deep : source_color = vec3(0.17, 0.4, 0.46);
uniform vec3 shallow : source_color = vec3(0.45, 0.66, 0.62);
uniform vec3 foam : source_color = vec3(1.0, 0.95, 0.85);
uniform float stream_length = 290.0;

varying vec3 wpos;

void vertex() {
	wpos = VERTEX;
	VERTEX.y += 0.015 * sin(TIME * 2.0 + VERTEX.x * 1.3 + VERTEX.z);
}

float streak(vec2 p) {
	return sin(p.x + 1.7 * sin(p.y * 0.7)) * sin(p.y + 1.3 * sin(p.x * 0.6));
}

void fragment() {
	float d = texture(depth_tex, SCREEN_UV).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
	float depth = max(VERTEX.z - v.z / v.w, 0.0);
	float along = COLOR.g * stream_length;
	vec2 p = vec2(wpos.x + wpos.z, along - TIME * 1.1) * vec2(1.6, 0.9);
	float s = streak(p) + 0.6 * streak(p * 2.1 + 3.0);
	vec3 col = mix(shallow, deep, smoothstep(0.05, 0.9, depth));
	col = mix(col, shallow * 1.25, smoothstep(0.75, 0.85, s) * 0.6);
	float edge = smoothstep(0.16 + 0.05 * s, 0.05, depth);
	float falling = smoothstep(0.25, 0.75, COLOR.r + 0.35 * streak(vec2((wpos.x - wpos.z) * 3.0, (along - TIME * 3.0) * 2.0)));
	float f = max(edge * 0.75, falling);
	ALBEDO = mix(col, foam, f);
	ALPHA = clamp(smoothstep(0.0, 0.06, depth) * mix(0.8, 0.95, f), 0.0, 1.0);
	ROUGHNESS = mix(0.18, 0.9, f);
	SPECULAR = 0.4;
	NORMAL = normalize(NORMAL + 0.06 * vec3(s, 0.0, streak(p * 1.4)));
}
