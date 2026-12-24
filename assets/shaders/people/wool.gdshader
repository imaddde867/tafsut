shader_type spatial;
render_mode cull_disabled;
// Woven wool on people. One weave serves everybody; the color, the border and the wear come from here.
// Vertex color carries numbers, not a color: r how open the fold is to the sky, g dust, b patches of wear,
// a how freely this spot moves in the wind. UV is in meters on the cloth, UV2.x the distance to the nearest hem.

uniform sampler2D weave_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D weave_shade : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float weave_size = 0.27;   // meters covered by one tile
uniform float weave_depth = 1.0;
uniform float weave_contrast = 0.6;
uniform vec3 wool : source_color = vec3(0.7, 0.62, 0.5);
uniform vec3 border : source_color = vec3(0.5, 0.2, 0.14);
uniform vec4 stripes = vec4(0.018, 0.05, 0.058, 0.066);   // two bands along the hem, from-to, in meters
uniform float border_strength = 0.85;
uniform vec3 dust : source_color = vec3(0.55, 0.44, 0.32);
uniform float fuzz = 0.35;
uniform float wind = 0.03;

void vertex() {
	vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float wave = sin(TIME * 1.7 + at.y * 3.0 + at.x * 1.5) + 0.5 * sin(TIME * 2.9 + at.z * 3.0 + at.y * 5.0);
	vec3 push = (inverse(MODEL_MATRIX) * vec4(0.9, 0.0, -0.35, 0.0)).xyz;
	VERTEX += push * wave * wind * COLOR.a;
}

void fragment() {
	vec2 uv = UV / weave_size;
	float thread = texture(weave_shade, uv).r * 2.0;
	float cloudy = texture(weave_shade, uv * 0.13 + 0.37).r * 2.0;
	float edge = UV2.x + (cloudy - 1.0) * 0.004;
	vec2 band = smoothstep(stripes.xz - 0.0015, stripes.xz + 0.0015, vec2(edge)) * smoothstep(stripes.yw + 0.0015, stripes.yw - 0.0015, vec2(edge));
	vec3 color = mix(wool, border, max(band.x, band.y) * border_strength);
	color *= mix(1.0, thread, weave_contrast) * mix(1.0, cloudy, 0.55) * mix(0.86, 1.14, COLOR.b);
	color = mix(color, color * 1.15 + 0.012, smoothstep(0.012, 0.0, edge));   // the last threads are paler and worn
	color = mix(color, dust * mix(0.8, 1.2, thread * 0.5), COLOR.g);
	float open = COLOR.r;
	float rim = pow(1.0 - clamp(dot(normalize(NORMAL), VIEW), 0.0, 1.0), 3.0);
	ALBEDO = color * mix(0.62, 1.0, open) * (1.0 + fuzz * rim);
	NORMAL_MAP = texture(weave_normal, uv).rgb;
	NORMAL_MAP_DEPTH = weave_depth;
	ROUGHNESS = 0.94;
	SPECULAR = 0.18;
	AO = open;
	AO_LIGHT_AFFECT = 0.25;
	BACKLIGHT = color * 0.10;
}
