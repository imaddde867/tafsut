// Laid over a textured body: the white hit flash, and the orange or red glow that warns of an attack.
// The warning must stay readable against amber haze, so it covers the skin and burns at the edges.
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, shadows_disabled;

uniform vec4 flash : source_color = vec4(1.0, 1.0, 1.0, 0.0);
uniform vec4 warn_color : source_color = vec4(1.0, 0.4, 0.05, 1.0);
uniform float warn = 0.0;

void fragment() {
	float edge = pow(1.0 - abs(dot(NORMAL, VIEW)), 1.6);
	float heat = clamp(warn, 0.0, 3.0);
	float glow = clamp(heat * (0.22 + 0.7 * edge), 0.0, 0.92);
	ALBEDO = mix(warn_color.rgb * (0.7 + heat * 0.8 * edge), flash.rgb, flash.a);
	ALPHA = max(glow, flash.a * 0.85);
}
