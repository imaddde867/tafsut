// Stylized stone and earth, projected from world space (no UVs needed), one shader for every
// rocky surface of a level. Meshes come from tools/blender/build_tamza_site.py and carry:
//   COLOR.r = random tint per stone, COLOR.g = darkening (soil, contact shadow).
shader_type spatial;

uniform sampler2D detail_map : filter_linear_mipmap_anisotropic, repeat_enable; // R mottling, G cracks, B grain
uniform sampler2D detail_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float texture_scale = 0.35;   // repeats per meter
uniform float normal_strength = 0.8;
uniform float crack_strength : hint_range(0.0, 1.0) = 0.5;

uniform vec3 color_a : source_color = vec3(0.45, 0.42, 0.38);
uniform vec3 color_b : source_color = vec3(0.6, 0.55, 0.47);
uniform float tint_variation : hint_range(0.0, 1.0) = 0.35;
uniform float roughness_value : hint_range(0.0, 1.0) = 0.92;

uniform vec3 band_color : source_color = vec3(0.42, 0.3, 0.25); // horizontal rock layers
uniform float band_strength : hint_range(0.0, 1.0) = 0.0;
uniform float band_height = 2.6;

uniform vec3 top_color : source_color = vec3(0.5, 0.48, 0.36);  // dust, lichen or dry grass on upward faces
uniform float top_amount : hint_range(0.0, 1.0) = 0.0;
uniform float top_sharpness = 4.0;

varying vec3 wpos;
varying vec3 wnormal;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnormal = MODEL_NORMAL_MATRIX * NORMAL;
}

void fragment() {
	vec3 n = normalize(wnormal);
	vec3 w = pow(abs(n), vec3(5.0));
	w /= w.x + w.y + w.z;
	vec3 p = wpos * texture_scale;
	vec3 d = texture(detail_map, p.zy).rgb * w.x + texture(detail_map, p.xz).rgb * w.y + texture(detail_map, p.xy).rgb * w.z;
	// A second, much larger read hides the tiling.
	vec3 pm = wpos * texture_scale * 0.17 + 0.37;
	float macro = texture(detail_map, pm.zy).r * w.x + texture(detail_map, pm.xz).r * w.y + texture(detail_map, pm.xy).r * w.z;

	float mottle = clamp((d.r - 0.5) * 1.1 + (macro - 0.5) * 1.5 + 0.5, 0.0, 1.0);
	vec3 col = mix(color_a, color_b, smoothstep(0.15, 0.85, mottle));
	float band = smoothstep(0.45, 0.6, fract((wpos.y + (macro - 0.5) * 4.0) / band_height)) * smoothstep(1.0, 0.92, fract((wpos.y + (macro - 0.5) * 4.0) / band_height));
	col = mix(col, band_color, band * band_strength);
	col *= 1.0 + (COLOR.r - 0.5) * tint_variation * 1.4;
	col *= 0.86 + 0.28 * d.b;

	float up = clamp(n.y + (d.r - 0.5) * 0.9 + (macro - 0.5) * 0.8, 0.0, 1.0);
	col = mix(col, top_color * (0.82 + 0.36 * d.b), pow(up, top_sharpness) * top_amount);
	col *= mix(1.0, d.g, crack_strength);
	col *= COLOR.g;

	// Triplanar normal mapping: tilt the world normal by each projection's texture.
	vec2 nx = texture(detail_normal, p.zy).rg * 2.0 - 1.0;
	vec2 ny = texture(detail_normal, p.xz).rg * 2.0 - 1.0;
	vec2 nz = texture(detail_normal, p.xy).rg * 2.0 - 1.0;
	vec3 tilt = vec3(0.0, nx.y, nx.x) * w.x + vec3(ny.x, 0.0, ny.y) * w.y + vec3(nz.x, nz.y, 0.0) * w.z;
	vec3 bumped = normalize(n + tilt * normal_strength);
	NORMAL = normalize((VIEW_MATRIX * vec4(bumped, 0.0)).xyz);

	ALBEDO = col;
	ROUGHNESS = roughness_value;
	SPECULAR = 0.25;
	AO = COLOR.g;
	AO_LIGHT_AFFECT = 0.4;
}
