shader_type spatial;
render_mode cull_disabled;
// Leather, wood, clay and woven bands: a real surface, colored by the mesh.

uniform sampler2D shade : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 tiles = vec2(1.0);
uniform float contrast = 0.8;
uniform float roughness = 0.75;
uniform float depth = 1.0;
uniform float shine = 0.35;

void fragment() {
	float t = texture(shade, UV * tiles).r * 2.0;
	ALBEDO = COLOR.rgb * max(0.0, mix(1.0, t, contrast));
	NORMAL_MAP = texture(normal_texture, UV * tiles).rgb;
	NORMAL_MAP_DEPTH = depth;
	ROUGHNESS = clamp(roughness + (1.0 - t) * 0.15, 0.1, 1.0);
	SPECULAR = shine;
}
