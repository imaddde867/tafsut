shader_type spatial;
render_mode cull_disabled;
// Straw, thorn and reed cut-outs. Loose ends (second texture coordinates) stir in the wind.

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 color : source_color = vec4(1.0);
uniform vec3 light_through : source_color = vec3(0.5, 0.36, 0.16);
uniform float cut : hint_range(0.0, 1.0) = 0.42;
uniform float normal_depth = 1.0;
uniform float sway = 0.012;                              // meters
instance uniform vec4 tint : source_color = vec4(1.0);

void vertex() {
	vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float gust = sin(TIME * 2.1 + at.x * 0.9 + at.z * 0.7) + 0.6 * sin(TIME * 5.3 + at.x * 3.1 + at.y * 4.0);
	VERTEX += (vec4(0.8, 0.25, 0.5, 0.0) * MODEL_MATRIX).xyz * gust * sway * UV2.x;
}

void fragment() {
	vec4 straw = texture(albedo_texture, UV);
	// Far away the thin ends blur and would vanish. Hold on to them.
	vec2 px = UV * vec2(textureSize(albedo_texture, 0));
	float away = max(0.0, 0.5 * log2(max(dot(dFdx(px), dFdx(px)), dot(dFdy(px), dFdy(px)))));
	ALPHA = straw.a * (1.0 + away * 0.28);
	ALPHA_SCISSOR_THRESHOLD = cut;
	ALBEDO = min(straw.rgb * color.rgb * tint.rgb * COLOR.rgb * 2.0, vec3(0.9));
	NORMAL_MAP = texture(normal_texture, UV).rgb;
	NORMAL_MAP_DEPTH = normal_depth;
	ROUGHNESS = 0.85;
	SPECULAR = 0.25;
	BACKLIGHT = light_through * COLOR.a;
	AO = COLOR.a;
	AO_LIGHT_AFFECT = 0.25;
}

// The usual soft shading, but only the sun shines through straw. A hearth indoors would otherwise
// light up the whole roof from inside.
void light() {
	float lit = max(dot(NORMAL, LIGHT), 0.0);
	float through = LIGHT_IS_DIRECTIONAL ? 1.0 - lit : 0.0;
	float shine = pow(max(dot(NORMAL, normalize(LIGHT + VIEW)), 0.0), 10.0) * lit * 0.02;
	DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION * (vec3(lit) + BACKLIGHT * through) / PI;
	SPECULAR_LIGHT += LIGHT_COLOR * ATTENUATION * shine;
}
