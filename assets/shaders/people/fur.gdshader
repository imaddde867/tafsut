shader_type spatial;
render_mode cull_disabled, depth_draw_opaque, alpha_to_coverage;
// Short hair and beards: layers of mesh cut through a repeating block of painted strands.
// UV and UV2.x are the place on a standard head, UV2.y the layer (1 at the skin, 0 at the tips),
// the vertex color is the hair color and its alpha how much grows there.

uniform sampler3D block : filter_linear_mipmap, repeat_enable;
uniform float curl = 1.0;              // 1 curls, 0 strands that hang

varying vec3 place;
varying float high;

void vertex() {
	place = vec3(UV.x, 1.0 - UV.y, UV2.x);
	high = 1.0 - UV2.y;
}

void fragment() {
	vec3 a = texture(block, place).rgb;
	vec3 b = texture(block, vec3(-place.y, place.x, place.z) * 0.63 + 0.37).rgb;
	float strand = max(mix(a.g, a.r, curl), mix(b.g, b.r, curl));
	float need = mix(0.08, 0.66, high) + pow(1.0 - COLOR.a, 0.8) * 0.8;
	ALPHA = clamp((strand - need) * 5.0 + 0.5, 0.0, 1.0);
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	ALPHA_ANTIALIASING_EDGE = 0.4;
	ALPHA_TEXTURE_COORDINATE = place.xy * 64.0;
	ALBEDO = COLOR.rgb * mix(0.35, 1.35, high) * (0.55 + 0.8 * mix(a.b, b.b, 0.5)) * (0.6 + 0.6 * strand);
	ROUGHNESS = 0.8;
	SPECULAR = 0.12;
	BACKLIGHT = COLOR.rgb * 0.4;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
