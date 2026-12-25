shader_type spatial;
render_mode cull_disabled;
// Things made by hand: wood, clay, hide, rope, stone, thatch. The model's own colours carry the baked
// shade, dirt and soot: 0.5 leaves the picture as it is, alpha is how much sky a spot can see.

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D roughness_texture : hint_default_white, filter_linear_mipmap;
uniform vec4 color : source_color = vec4(1.0);
uniform float normal_depth = 1.0;
uniform float roughness = 0.92;
uniform float specular = 0.3;
uniform vec3 light_through : source_color = vec3(0.0);   // thin things glow a little against the sun
instance uniform vec4 tint : source_color = vec4(1.0);   // so two alike do not look alike

void fragment() {
	ALBEDO = min(texture(albedo_texture, UV).rgb * color.rgb * tint.rgb * COLOR.rgb * 2.0, vec3(0.9));
	NORMAL_MAP = texture(normal_texture, UV).rgb;
	NORMAL_MAP_DEPTH = normal_depth;
	ROUGHNESS = roughness * texture(roughness_texture, UV).r;
	SPECULAR = specular;
	BACKLIGHT = light_through * COLOR.a;
	AO = COLOR.a;
	AO_LIGHT_AFFECT = 0.25;
}
