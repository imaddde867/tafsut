shader_type spatial;
render_mode cull_disabled;
// Clay and chopped straw smeared over woven sticks. Second texture coordinates: x = how cracked, y = how damp.

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D crack_texture : filter_linear_mipmap_anisotropic;   // normal x, normal y, how deep
uniform vec4 color : source_color = vec4(1.0);
uniform float normal_depth = 1.2;
uniform float crack_scale = 2.3;
instance uniform vec4 tint : source_color = vec4(1.0);

void fragment() {
	vec3 crack = texture(crack_texture, UV * crack_scale + 0.13).rgb;
	// Fine cracks open first in the middle of a dry patch, then the whole net.
	float open = smoothstep(mix(0.05, 0.55, UV2.x), 0.0, crack.b) * smoothstep(0.02, 0.5, UV2.x);
	vec3 wall = texture(albedo_texture, UV).rgb * color.rgb * tint.rgb * COLOR.rgb * 2.0;
	float large = texture(albedo_texture, UV * 0.23 + 0.4).g / 0.24;   // no two square metres alike
	wall *= mix(1.0, clamp(large, 0.6, 1.4), 0.35);
	wall = mix(wall, wall * vec3(0.20, 0.17, 0.15), open);
	wall = mix(wall, wall * vec3(0.50, 0.45, 0.42), UV2.y);
	ALBEDO = min(wall, vec3(0.85));
	vec3 n = texture(normal_texture, UV).rgb;
	n.xy += (crack.xy - 0.5) * smoothstep(0.05, 0.6, UV2.x);
	NORMAL_MAP = n;
	NORMAL_MAP_DEPTH = normal_depth;
	ROUGHNESS = mix(0.95, 0.7, UV2.y);
	SPECULAR = 0.25;
	AO = COLOR.a * (1.0 - open * 0.5);
	AO_LIGHT_AFFECT = 0.25;
}
