shader_type spatial;
// The ground, near and far. Photographed soils mixed by two painted maps (tools/look/build_land.py),
// rock wherever it is steep, and large patches of color where no texture could be seen any more.

uniform sampler2D ground_mask : filter_linear, repeat_disable;    // r path, g wet bank, b field, r+b floor inside the stones
uniform sampler2D ground_cover : filter_linear, repeat_disable;   // r tall grass, g short grass, b green
uniform sampler2D grass_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D path_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D path_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D mud_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D mud_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D floor_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D floor_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float furrow_turn = 0.0;

varying vec3 place;
varying vec3 up;

float hash(vec2 p) {
	p = fract(p * vec2(0.1031, 0.1030));
	p += dot(p, p.yx + 33.33);
	return fract((p.x + p.y) * p.x);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

float layers(vec2 p) {
	float sum = 0.0;
	float size = 0.5;
	for (int i = 0; i < 4; i++) {
		sum += noise(p) * size;
		p = p * 2.03 + 17.0;
		size *= 0.52;
	}
	return sum;
}

void vertex() {
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	up = NORMAL;
}

void fragment() {
	vec2 at = place.xz;
	vec2 dx = dFdx(at);
	vec2 dy = dFdy(at);
	float away = length(VERTEX);
	vec3 steep_side = normalize(up);
	bool inner = max(abs(at.x), abs(at.y)) < 127.5;
	vec3 mask = inner ? textureLod(ground_mask, (at + 128.0) / 256.0, 0.0).rgb : vec3(0.0);
	vec3 cover = inner ? textureLod(ground_cover, (at + 128.0) / 256.0, 0.0).rgb : vec3(0.7, 0.4, 0.15);
	cover = mix(vec3(0.7, 0.4, 0.15), cover, smoothstep(127.0, 105.0, max(abs(at.x), abs(at.y))));

	float grain = noise(at * 2.2) - 0.5;
	float fine = noise(at * 7.0) - 0.5;
	float edge = grain * 0.7 + fine * 0.45;
	float bare_floor = smoothstep(0.35, 0.65, min(mask.r, mask.b) + edge * 0.6);
	float path = smoothstep(0.35, 0.62, mask.r + edge) * (1.0 - bare_floor);
	float field = smoothstep(0.4, 0.6, mask.b + edge * 0.3) * (1.0 - bare_floor);
	float wet = smoothstep(0.35, 0.65, mask.g + edge * 0.5);
	float rock = smoothstep(0.80, 0.66, steep_side.y + edge * 0.10) * (1.0 - wet * 0.5);

	float patches = layers(at * 0.06);
	float broad = layers(at * 0.021 + 40.0);
	float near = 1.0 - smoothstep(35.0, 110.0, away);

	// Soil under the grass. Two sizes of the same photograph hide that it repeats.
	vec3 color = textureGrad(grass_albedo, at * 0.38, dx * 0.38, dy * 0.38).rgb;
	vec3 color2 = textureGrad(grass_albedo, at.yx * 0.083 + 0.37, dx.yx * 0.083, dy.yx * 0.083).rgb;
	color = mix(color, color2, 0.35) * vec3(1.0, 0.86, 0.62) * mix(0.62, 1.12, smoothstep(0.3, 0.66, patches));
	vec2 lean = (textureGrad(grass_normal, at * 0.38, dx * 0.38, dy * 0.38).xy * 2.0 - 1.0);

	// What the grass looks like from afar: gold, straw and olive in wide patches.
	vec3 gold = mix(vec3(0.32, 0.24, 0.105), vec3(0.45, 0.355, 0.18), smoothstep(0.35, 0.6, patches));
	gold = mix(gold, vec3(0.145, 0.150, 0.045), clamp(cover.b * 0.9 + smoothstep(0.52, 0.70, broad) * 0.65, 0.0, 1.0));
	gold = mix(gold, vec3(0.27, 0.20, 0.115), smoothstep(0.42, 0.30, broad) * 0.6);
	// The hills around: olive, gold and dun in the patches of the approved pictures, bare earth where steep.
	float tone = layers(at * 0.03 + 5.0) * 1.05;
	vec3 hills = mix(vec3(0.10, 0.115, 0.040), vec3(0.23, 0.20, 0.075), smoothstep(0.36, 0.48, tone));
	hills = mix(mix(hills, vec3(0.32, 0.24, 0.105), smoothstep(0.48, 0.56, tone)), vec3(0.13, 0.13, 0.05), smoothstep(0.56, 0.68, tone));
	hills = mix(vec3(0.27, 0.23, 0.18), hills, mix(0.2, 1.0, smoothstep(0.72, 0.93, steep_side.y)));
	gold = mix(gold, hills, smoothstep(70.0, 150.0, away));
	float grassy = clamp(cover.r * 0.9 + cover.g * 0.45, 0.0, 1.0);
	color = mix(color, gold, grassy * mix(0.92, 0.28, near));

	if (path > 0.004) {
		vec3 c = textureGrad(path_albedo, at * 0.42, dx * 0.42, dy * 0.42).rgb;
		c = mix(c, textureGrad(path_albedo, at.yx * 0.11, dx.yx * 0.11, dy.yx * 0.11).rgb, 0.35);
		color = mix(color, c * vec3(1.16, 1.0, 0.82) * mix(0.85, 1.12, patches), path);
		lean = mix(lean, textureGrad(path_normal, at * 0.42, dx * 0.42, dy * 0.42).xy * 2.0 - 1.0, path);
	}
	if (field > 0.004) {
		vec2 row = vec2(cos(furrow_turn), sin(furrow_turn));
		float across = dot(at, row) * TAU / 0.36;
		vec3 c = textureGrad(mud_albedo, at * 0.5, dx * 0.5, dy * 0.5).rgb * vec3(0.95, 0.82, 0.66) * (0.72 + 0.28 * sin(across));
		color = mix(color, c, field);
		lean = mix(lean, textureGrad(mud_normal, at * 0.5, dx * 0.5, dy * 0.5).xy * 2.0 - 1.0 + row * cos(across) * vec2(-0.45, 0.45) * near, field);
	}
	float shine = 0.0;
	if (wet > 0.004) {
		vec3 c = textureGrad(mud_albedo, at * 0.33, dx * 0.33, dy * 0.33).rgb * vec3(0.62, 0.54, 0.42);
		color = mix(color, c, wet);
		lean = mix(lean, textureGrad(mud_normal, at * 0.33, dx * 0.33, dy * 0.33).xy * 2.0 - 1.0, wet);
		shine = wet;
	}
	if (bare_floor > 0.004) {
		// Cold and grey: the ground inside the stones is not like the land around it.
		vec3 c = textureGrad(floor_albedo, at * 0.27, dx * 0.27, dy * 0.27).rgb;
		c = mix(c, textureGrad(floor_albedo, at.yx * 0.071 + 0.2, dx.yx * 0.071, dy.yx * 0.071).rgb, 0.4);
		float grey = dot(c, vec3(0.3, 0.55, 0.15));
		c = mix(c, vec3(grey) * vec3(0.98, 0.99, 1.02), 0.72) * mix(0.62, 1.0, smoothstep(0.3, 0.7, layers(at * 0.23 + 9.0)));
		color = mix(color, c, bare_floor);
		lean = mix(lean, textureGrad(floor_normal, at * 0.27, dx * 0.27, dy * 0.27).xy * 2.0 - 1.0, bare_floor);
	}
	vec3 bump = vec3(lean.x, 0.0, -lean.y) * 0.9;
	if (rock > 0.004) {
		vec3 side = pow(abs(steep_side), vec3(4.0));
		side /= side.x + side.y + side.z;
		float size = 0.17;
		vec3 q = place * size;
		vec3 qx = dFdx(place) * size;
		vec3 qy = dFdy(place) * size;
		vec3 c = textureGrad(rock_albedo, q.zy, qx.zy, qy.zy).rgb * side.x + textureGrad(rock_albedo, q.xz, qx.xz, qy.xz).rgb * side.y
				+ textureGrad(rock_albedo, q.xy, qx.xy, qy.xy).rgb * side.z;
		vec2 nx = textureGrad(rock_normal, q.zy, qx.zy, qy.zy).xy * 2.0 - 1.0;
		vec2 ny = textureGrad(rock_normal, q.xz, qx.xz, qy.xz).xy * 2.0 - 1.0;
		vec2 nz = textureGrad(rock_normal, q.xy, qx.xy, qy.xy).xy * 2.0 - 1.0;
		vec3 b = vec3(0.0, nx.y, nx.x) * side.x + vec3(ny.x, 0.0, -ny.y) * side.y + vec3(nz.x, nz.y, 0.0) * side.z;
		c = mix(c, vec3(0.27, 0.215, 0.155), smoothstep(60.0, 300.0, away) * 0.6);
		color = mix(color, c * vec3(1.0, 0.93, 0.82) * mix(0.7, 1.1, patches), rock);
		bump = mix(bump, b * 1.3, rock);
	}
	bump *= mix(0.12, 1.0, 1.0 - smoothstep(8.0, 45.0, away));   // farther off, bumps would only flicker
	ALBEDO = color;
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(steep_side + bump), 0.0)).xyz);
	ROUGHNESS = mix(0.95, 0.45, shine);
	SPECULAR = mix(0.2, 0.45, shine);
}
