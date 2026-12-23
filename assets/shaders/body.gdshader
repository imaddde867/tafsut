// Bodies: the same flat facets as the valley, plus the two signals the fight needs.
// warn = the Brute's orange or red glow (same colour and strength as the capsule had), flash = just hit.
shader_type spatial;
render_mode diffuse_lambert, specular_disabled, cull_back;

uniform vec3 rim_color : source_color = vec3(1.0, 0.78, 0.55);
uniform float rim = 0.25;
uniform vec3 warn_color : source_color = vec3(0.0);
uniform float warn = 0.0;
uniform vec4 flash : source_color = vec4(1.0, 1.0, 1.0, 0.0);

void fragment() {
	float edge = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	float form = mix(0.4, 1.0, clamp(dot(NORMAL, VIEW), 0.0, 1.0));  // keeps the shape readable inside the glow
	ALBEDO = COLOR.rgb * (1.0 - flash.a);
	ROUGHNESS = 1.0;
	EMISSION = (rim_color * COLOR.rgb * edge * rim + warn_color * warn * form) * (1.0 - flash.a) + flash.rgb * flash.a;
}
