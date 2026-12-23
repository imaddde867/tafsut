// The valley floor: one flat colour per facet, golden on heights and green in the hollows,
// with the pale paths, wet banks and the ploughed field painted on from a mask.
// COLOR.r = random tint per facet.
shader_type spatial;
render_mode diffuse_lambert, specular_disabled;

uniform sampler2D mask : filter_linear_mipmap, repeat_disable; // R path, G wet, B field
uniform float half_size = 128.0;
uniform vec3 green : source_color = vec3(0.4, 0.49, 0.24);
uniform vec3 olive : source_color = vec3(0.6, 0.58, 0.29);
uniform vec3 gold : source_color = vec3(0.82, 0.66, 0.34);
uniform vec3 path : source_color = vec3(0.96, 0.84, 0.62);
uniform vec3 wet : source_color = vec3(0.5, 0.42, 0.33);
uniform vec3 field : source_color = vec3(0.62, 0.42, 0.27);
uniform vec3 ash : source_color = vec3(0.56, 0.52, 0.5);  // where the mask is both path and field: inside the stones
uniform vec3 rock : source_color = vec3(0.66, 0.5, 0.47);

varying vec3 wpos;
varying vec3 wnormal;
varying flat float tint;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnormal = NORMAL;
	tint = COLOR.r;
}

void fragment() {
	vec4 m = texture(mask, (wpos.xz + half_size) / (2.0 * half_size));
	float patches = sin(wpos.x * 0.071 + 1.3) * sin(wpos.z * 0.063) + 0.5 * sin(wpos.x * 0.17 - wpos.z * 0.13);
	float h = clamp((wpos.y - 4.0) / 9.5 + patches * 0.16 + (tint - 0.5) * 0.24, 0.0, 1.0);
	vec3 col = mix(green, olive, smoothstep(0.0, 0.42, h));
	col = mix(col, gold, smoothstep(0.36, 0.95, h));
	col = mix(col, rock, smoothstep(0.84, 0.74, wnormal.y + (tint - 0.5) * 0.06));
	col = mix(col, field, smoothstep(0.4, 0.6, m.b));
	col = mix(col, wet, smoothstep(0.4, 0.6, m.g));
	col = mix(col, path, smoothstep(0.42, 0.56, m.r) * 0.92);
	col = mix(col, ash, smoothstep(0.35, 0.65, min(m.r, m.b)));
	ALBEDO = col * (0.95 + 0.1 * tint);
	ROUGHNESS = 1.0;
}
