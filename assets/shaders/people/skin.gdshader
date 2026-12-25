shader_type spatial;
// Skin: painted color and relief, light that sinks in a little, ears and noses that glow against the sun.

uniform sampler2D color_texture : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D gloss_texture : filter_linear_mipmap;   // r roughness, g how thin the skin is
uniform float depth = 1.0;
uniform vec3 tint : source_color = vec3(1.0);

void fragment() {
	vec3 color = texture(color_texture, UV).rgb * tint;
	vec2 gloss = texture(gloss_texture, UV).rg;
	ALBEDO = color;
	NORMAL_MAP = texture(normal_texture, UV).rgb;
	NORMAL_MAP_DEPTH = depth;
	ROUGHNESS = gloss.r;
	SPECULAR = 0.42;
	SSS_STRENGTH = 0.12 + 0.18 * gloss.g;
	BACKLIGHT = color * vec3(0.55, 0.16, 0.08) * gloss.g;
}
