shader_type spatial;
render_mode cull_disabled;
// Glowing coals: they breathe slowly, brighter where air gets between them.

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap;
uniform vec3 glow : source_color = vec3(1.0, 0.22, 0.03);
uniform float strength = 5.0;
varying vec3 at;

float hash(vec3 p) {
	return fract(sin(dot(p, vec3(12.99, 78.23, 37.72))) * 43758.5453);
}

float soft_noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
			mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void vertex() {
	at = VERTEX;
}

void fragment() {
	float cells = abs(soft_noise(at * 42.0) - 0.5) * 2.0;
	float veins = pow(1.0 - cells, 3.0) * smoothstep(0.25, 0.7, soft_noise(at * 14.0 + vec3(0.0, TIME * 0.10, 0.0)));
	float breath = 0.75 + 0.25 * sin(TIME * 1.3 + soft_noise(at * 9.0) * 9.0);
	ALBEDO = texture(albedo_texture, UV).rgb * 0.45;
	EMISSION = mix(glow, vec3(1.0, 0.55, 0.16), veins * veins) * (0.06 + veins) * breath * strength * COLOR.r * 2.0;
	ROUGHNESS = 0.95;
	AO = COLOR.a;
}
