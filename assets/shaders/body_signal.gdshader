// Laid over a textured body: the white hit flash, and the orange or red glow that warns of an attack.
// The body heats up like metal in a forge: its shape stays readable under the colour, the edges burn.
// It covers most of the skin on purpose, because haze and low sun are orange too.
// Red (cannot be blocked) also beats fast, so it differs from orange by more than its colour.
shader_type spatial;
render_mode unshaded, blend_premul_alpha, depth_draw_never, shadows_disabled, cull_disabled;

uniform vec4 flash : source_color = vec4(1.0, 1.0, 1.0, 0.0);
uniform vec4 warn_color : source_color = vec4(1.0, 0.4, 0.05, 1.0);
uniform float warn = 0.0;
// For hair and torn cloth: glow only where the picture has something.
uniform sampler2D shape : source_color, hint_default_white, filter_linear_mipmap;
uniform float cut = 0.0;

void fragment() {
	if (texture(shape, UV).a < cut) {
		discard;
	}
	float edge = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.2);
	float heat = clamp(warn / 3.0, 0.0, 1.6);
	float red = 1.0 - smoothstep(0.1, 0.25, warn_color.g);
	float beat = mix(1.0, 0.85 + 0.35 * sin(TIME * 26.0), red);
	vec3 burn = warn_color.rgb * heat * beat * (0.32 + 1.7 * edge);
	float cover = clamp(heat * (0.40 + 0.48 * edge), 0.0, 0.88);
	ALBEDO = mix(burn, flash.rgb * 0.9, flash.a);
	ALPHA = max(cover, flash.a * 0.85);
}
