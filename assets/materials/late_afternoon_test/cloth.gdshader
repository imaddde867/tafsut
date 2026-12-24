shader_type spatial;
render_mode cull_disabled;
// Heavy wool that stirs a little at the hem.

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic;
uniform float still_height = 1.35;   // meters; the cloth hangs from here
uniform float brightness = 1.35;
uniform float sway = 0.05;

void vertex() {
	float loose = clamp((still_height - VERTEX.y) / still_height, 0.0, 1.0);
	float wave = sin(TIME * 1.7 + VERTEX.y * 3.0 + VERTEX.x * 4.0) + 0.5 * sin(TIME * 2.9 + VERTEX.z * 7.0);
	VERTEX.xz += vec2(0.9, -0.35) * wave * sway * loose * loose;
}

void fragment() {
	ALBEDO = texture(albedo_texture, UV).rgb * brightness;
	NORMAL_MAP = texture(normal_texture, UV).rgb;
	ROUGHNESS = 0.92;
	SPECULAR = 0.25;
}
