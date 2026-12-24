shader_type spatial;
render_mode cull_disabled, depth_draw_opaque, alpha_to_coverage;
// Strips of hair, beard and lashes. Everybody shares the picture; the vertex color is the hair color.

uniform sampler2D strands : filter_linear_mipmap_anisotropic, repeat_disable;
uniform float cut = 0.42;

void fragment() {
	vec4 t = texture(strands, UV);
	ALBEDO = COLOR.rgb * (0.35 + 1.5 * t.r);
	// far away the mipmaps thin the hair out, so ask for less
	vec2 size = vec2(textureSize(strands, 0));
	vec2 dx = dFdx(UV * size);
	vec2 dy = dFdy(UV * size);
	float level = max(0.0, 0.5 * log2(max(dot(dx, dx), dot(dy, dy))));
	ALPHA = clamp(t.a * (1.0 + level * 0.25), 0.0, 1.0);
	ALPHA_SCISSOR_THRESHOLD = cut;
	ALPHA_ANTIALIASING_EDGE = 0.3;
	ALPHA_TEXTURE_COORDINATE = UV * size;
	ROUGHNESS = 0.62;
	SPECULAR = 0.16;
	ANISOTROPY = 0.7;
	ANISOTROPY_FLOW = vec2(0.0, 1.0);
	BACKLIGHT = COLOR.rgb * 0.5;
}
