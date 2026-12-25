shader_type spatial;
// Combed or knotted hair with no gaps: the mass under the strips, braids, a bun.

uniform sampler2D strands : filter_linear_mipmap_anisotropic, repeat_enable;

void fragment() {
	float t = texture(strands, UV).r;
	float dx = texture(strands, UV + vec2(0.004, 0.0)).r - texture(strands, UV - vec2(0.004, 0.0)).r;
	ALBEDO = COLOR.rgb * (0.25 + 1.6 * t);
	NORMAL_MAP = normalize(vec3(-dx * 1.6, 0.0, 1.0)) * 0.5 + 0.5;
	ROUGHNESS = 0.58;
	SPECULAR = 0.18;
	ANISOTROPY = 0.6;
	ANISOTROPY_FLOW = vec2(0.0, 1.0);
}
