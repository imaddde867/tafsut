shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// A simulated fire (tools/look/fire_sim.py) played as a strip of 64 pictures on a card that turns to
// the camera. The pictures hold heat, thin bright edges and glow; the colours are made here.

uniform sampler2D pictures : filter_linear_mipmap, repeat_disable;
uniform sampler2D depth_texture : hint_depth_texture, repeat_disable, filter_nearest;
uniform float pictures_per_second = 26.0;
uniform float strength = 1.0;
uniform float solid = 0.55;             // how much the hot core hides what is behind; matters against a bright sky
uniform float haze_distance = 85.0;     // meters
uniform vec3 cool : source_color = vec3(1.0, 0.50, 0.05);
uniform vec3 warm : source_color = vec3(1.0, 0.62, 0.20);
uniform vec3 hot : source_color = vec3(1.0, 0.86, 0.52);
instance uniform float start = 0.0;     // so two fires never burn in step
instance uniform float mirror = 1.0;    // -1 turns the pictures round
varying vec3 view_at;

void vertex() {
	// Stand upright, but lean a little back when seen from above, so the fire keeps its height.
	vec3 at = MODEL_MATRIX[3].xyz;
	vec3 up = normalize(mix(vec3(0.0, 1.0, 0.0), INV_VIEW_MATRIX[1].xyz, 0.35));
	vec3 side = normalize(cross(up, CAMERA_POSITION_WORLD - at));
	vec2 size = vec2(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz));
	vec3 world = at + side * VERTEX.x * size.x * mirror + up * VERTEX.y * size.y;
	view_at = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
	POSITION = PROJECTION_MATRIX * vec4(view_at, 1.0);
}

vec3 picture(float number, vec2 uv, vec2 dx, vec2 dy) {
	number = mod(floor(number), 64.0);
	vec2 cell = vec2(mod(number, 8.0), floor(number / 8.0));
	vec3 c = textureGrad(pictures, (cell + clamp(uv, 0.004, 0.996)) / 8.0, dx, dy).rgb;
	return c * c;   // stored as square roots, for finer dark steps
}

void fragment() {
	float now = TIME * pictures_per_second + start * 64.0;
	vec2 dx = dFdx(UV) / 8.0;
	vec2 dy = dFdy(UV) / 8.0;
	vec3 fire = mix(picture(now, UV, dx, dy), picture(now + 1.0, UV, dx, dy), fract(now));
	float heat = fire.r + fire.g * 0.35;
	vec3 color = cool * smoothstep(0.0, 0.22, heat) * 0.55;
	color = mix(color, warm * 1.15, smoothstep(0.10, 0.50, heat));
	color = mix(color, hot * 2.3, smoothstep(0.45, 1.15, heat));
	color += cool * (fire.b * 0.10 + fire.g * 0.25);
	// Melt into logs and stones instead of cutting through them.
	float depth = textureLod(depth_texture, SCREEN_UV, 0.0).r;
	vec4 behind = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, depth, 1.0);
	float room = depth <= 0.0 ? 1.0 : smoothstep(0.0, 0.22, view_at.z - behind.z / behind.w);
	float air = exp(-length(view_at) / haze_distance * 0.75);
	float foot = smoothstep(0.0, 0.10, 1.0 - UV.y);
	ALBEDO = color * strength * room * air * foot;
	ALPHA = clamp(heat * 1.3, 0.0, 1.0) * solid * room * air * foot;
}
