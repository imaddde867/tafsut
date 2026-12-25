shader_type spatial;
render_mode unshaded, fog_disabled, depth_test_disabled, depth_draw_never, cull_disabled, shadows_disabled;
// The haze of the approved pictures, drawn over the finished view on one big quad: thicker with
// distance, thicker low down, and warmer toward the sun.

uniform sampler2D depth_texture : hint_depth_texture, repeat_disable, filter_nearest;
uniform vec3 sun_direction = vec3(0.0, 0.0, -1.0);   // toward the sun
uniform vec3 haze_color = vec3(0.60, 0.37, 0.21);
uniform vec3 sun_haze_color = vec3(1.15, 0.62, 0.27);
uniform float distance_scale = 120.0;                // meters
uniform float height_scale = 26.0;                   // meters
uniform float strength = 0.93;
uniform float base_height = 6.0;                    // meters: where the thick low haze lies

void vertex() {
	POSITION = vec4(VERTEX.xy * 2.0, 1.0, 1.0);
}

void fragment() {
	float depth = textureLod(depth_texture, SCREEN_UV, 0.0).r;
	if (depth <= 0.0) {
		discard;   // the sky has its own haze
	}
	vec4 view = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, depth, 1.0);
	view.xyz /= view.w;
	vec3 toward = normalize((INV_VIEW_MATRIX * vec4(view.xyz, 0.0)).xyz);
	float height = max((INV_VIEW_MATRIX * vec4(view.xyz, 1.0)).y - base_height, 0.0);
	float thickness = 0.75 * exp(-height / height_scale) + 0.25;
	float amount = strength * (1.0 - exp(-length(view.xyz) / distance_scale * thickness));
	float glow = pow(max(dot(toward, sun_direction), 0.0), 6.0);
	ALBEDO = mix(haze_color, sun_haze_color, glow);
	ALPHA = amount;
}
