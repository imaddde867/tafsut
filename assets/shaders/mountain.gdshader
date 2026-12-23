// Distant ridges: bare rock with snow on the high, gentler slopes. Haze comes from the scene fog.
shader_type spatial;

uniform vec3 rock_low : source_color = vec3(0.36, 0.31, 0.27);
uniform vec3 rock_high : source_color = vec3(0.4, 0.38, 0.4);
uniform vec3 snow : source_color = vec3(0.86, 0.9, 0.97);
uniform float snow_line = 95.0;

varying vec3 wpos;
varying vec3 wnormal;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnormal = NORMAL;
}

void fragment() {
	vec3 n = normalize(wnormal);
	float h = wpos.y + sin(wpos.x * 0.031) * 14.0 + sin(wpos.z * 0.043 + wpos.x * 0.017) * 12.0;
	vec3 col = mix(rock_low, rock_high, smoothstep(-20.0, 130.0, h));
	float s = smoothstep(snow_line - 25.0, snow_line + 45.0, h) * smoothstep(0.42, 0.72, n.y + (h - snow_line) * 0.0016);
	ALBEDO = mix(col, snow, s);
	ROUGHNESS = 0.95;
	SPECULAR = 0.1;
}
