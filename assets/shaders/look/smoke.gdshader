shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Smoke takes its colour from the air it rises into, brighter on the side toward the sun, and glows
// from below near its fire. Drawn after the haze, so it works out its own share of haze.

uniform sampler2D puffs : filter_linear_mipmap, repeat_disable;     // lit from right, above and left; alpha = thickness
uniform sampler2D depth_texture : hint_depth_texture, repeat_disable, filter_nearest;
uniform vec3 sun_direction = vec3(0.0, 0.3, -1.0);   // toward the sun
uniform vec3 sun_color = vec3(1.0, 0.56, 0.24);
uniform vec3 haze_color = vec3(0.60, 0.37, 0.21);
uniform vec3 sun_haze_color = vec3(1.15, 0.62, 0.27);
uniform float haze_distance = 150.0;                 // meters
uniform float haze_strength = 0.93;
uniform float thickness = 0.5;
uniform vec3 fire_color = vec3(1.0, 0.42, 0.13);
uniform float fire_glow = 0.0;
varying vec3 view_at;
varying float age;
varying float pick;

void vertex() {
	float turn = (INSTANCE_CUSTOM.x) * 0.35;      // only a little: the light is painted in
	float size = length(MODEL_MATRIX[0].xyz);
	vec2 v = vec2(VERTEX.x * cos(turn) - VERTEX.y * sin(turn), VERTEX.x * sin(turn) + VERTEX.y * cos(turn)) * size;
	view_at = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0)).xyz + vec3(v, 0.0);
	POSITION = PROJECTION_MATRIX * vec4(view_at, 1.0);
	age = INSTANCE_CUSTOM.y;
	pick = floor(fract(INSTANCE_CUSTOM.x * 7.31 + float(INSTANCE_ID) * 0.37) * 4.0);
}

void fragment() {
	vec4 puff = texture(puffs, (vec2(mod(pick, 2.0), floor(pick / 2.0)) + clamp(UV, 0.01, 0.99)) * 0.5);
	vec3 sun = (VIEW_MATRIX * vec4(sun_direction, 0.0)).xyz;
	float lit = puff.r * max(sun.x, 0.0) + puff.b * max(-sun.x, 0.0) + puff.g * max(sun.y, 0.0) + 0.35 * max(sun.z, 0.0);
	vec3 look = normalize(view_at);
	float toward = pow(max(dot(look, sun), 0.0), 6.0);
	lit += toward * (1.0 - puff.a) * 1.6;                     // thin edges shine against the sun
	vec3 air = mix(haze_color, sun_haze_color, toward);
	vec3 soot = vec3(0.55, 0.52, 0.50);
	vec3 color = mix(air * soot, air, smoothstep(0.0, 0.5, age)) * (0.55 + 0.35 * puff.g) + sun_color * lit * 0.30;
	color += fire_color * fire_glow * exp(-age * 16.0) * (1.2 - puff.g);
	float away = haze_strength * (1.0 - exp(-length(view_at) / haze_distance * 0.7));
	color = mix(color, air, away);
	float depth = textureLod(depth_texture, SCREEN_UV, 0.0).r;
	vec4 behind = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, depth, 1.0);
	float room = depth <= 0.0 ? 1.0 : smoothstep(0.0, 0.9, view_at.z - behind.z / behind.w);
	ALBEDO = color;
	ALPHA = puff.a * COLOR.a * thickness * room * smoothstep(0.4, 2.0, -view_at.z) * (1.0 - away * 0.45);
}
