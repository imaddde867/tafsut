shader_type spatial;
render_mode cull_disabled;
// The grass of the whole valley. Every square of land draws the same handful of tufts; this shader
// sets each one down on the ground, drops those that don't belong there (paths, water, rock) and
// colors it by its place. Wind comes in gusts that travel over the land. Also used, with
// "planted", for barley, reeds, dwarf palms and diss, which already stand where they belong.

uniform bool planted = false;
uniform bool tall = true;
uniform bool ears = false;             // vertex red = 1 on ears of grain and reed plumes
uniform sampler2D heights : filter_nearest, repeat_disable;
uniform sampler2D ground_cover : filter_linear, repeat_disable;
uniform vec3 color_a = vec3(0.55, 0.42, 0.22);
uniform vec3 color_b = vec3(0.68, 0.52, 0.27);
uniform vec3 color_tip = vec3(0.84, 0.65, 0.37);
uniform vec3 color_ear = vec3(0.72, 0.52, 0.24);
uniform vec3 color_green = vec3(0.20, 0.24, 0.065);
uniform vec3 color_straw = vec3(0.80, 0.64, 0.38);
uniform vec3 color_low = vec3(0.60, 0.50, 0.38);
uniform float shade = 0.5;             // how much of the light of the sky gets in
uniform float see_through = 0.5;
uniform float bend = 0.22;             // meters a blade one meter tall leans in a gust
uniform float starts = 0.0;            // meters from the camera: where these tufts take over from finer ones
uniform float ends = 1000.0;           // and where they give way to simpler ones
uniform bool own_place = false;        // the finer ones stand in the very same places: swap, don't blend
const float PIXEL = 0.0009;            // meters a pixel covers at a distance of one meter, about
global uniform vec4 wind_gust;         // xy direction, z strength, w how far the gusts have come
global uniform vec4 walker;            // where the hero stands; the grass gives way
global uniform vec4 walker_2;          // and the giant

varying vec3 leaf_tone;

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

vec2 step_aside(vec2 root, vec4 who, out float near) {
	vec2 away = root - who.xz;
	near = 1.0 - smoothstep(0.25 * who.w, 0.95 * who.w, length(away));
	return normalize(away + 0.001) * near * 0.55;
}

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	mat3 turn = mat3(MODEL_MATRIX);
	float size2 = dot(turn[0], turn[0]);
	float random = hash(root.xz * 7.3);
	float random2 = hash(root.zx * 5.1 + 11.0);
	float height = max(VERTEX.y, 0.0);
	// Neighbours look alike and lean alike: the grass lies in locks, not in single blades. That is softer, and flickers less.
	float lock = noise(root.xz * 1.9 + 3.0) * 0.65 + noise(root.xz * 4.7 + 9.0) * 0.35;
	vec3 base = mix(color_a, color_b, planted ? random : clamp(lock * 1.3 - 0.15 + (random - 0.5) * 0.2, 0.0, 1.0));
	vec3 tip = color_tip * (planted ? 1.0 : mix(0.80, 1.10, lock));
	vec3 push = vec3(0.0);
	float keep = 1.0;
	if (!planted) {
		vec3 cover = textureLod(ground_cover, (root.xz + 128.0) / 256.0, 0.0).rgb;
		float amount = tall ? cover.r : cover.g;
		float patches = noise(root.xz * 0.16);
		float size = mix(0.85, 1.25, noise(root.xz * 0.09 + 30.0)) * mix(0.55, 1.0, smoothstep(random2, random2 + 0.4, amount));
		// The player's camera, also while a shadow is drawn (there, "the camera" is the sun).
		float eye = distance(MAIN_CAM_INV_VIEW_MATRIX[3].xz, root.xz);
		float early = 0.9 + 0.2 * random;
		if (own_place && starts > 0.0) {
			size *= step(starts * early, eye);
		} else {
			size *= starts > 0.0 ? smoothstep(starts * 0.78, starts, eye) : 1.0;
		}
		if (own_place && starts == 0.0) {
			size *= step(eye, ends * early);
		} else {
			size *= 1.0 - smoothstep(ends, ends * 1.12, eye);
		}
		keep = amount > random2 ? size : 0.0;
		// A blade never gets thinner than a pixel: thin things flicker.
		vec3 middle = VERTEX;
		float width = max(abs(UV.x), UV.x == 0.0 ? 0.0 : PIXEL * eye * 0.75 * (1.0 - 0.6 * min(UV.y, 1.0)) / max(size, 0.3));
		VERTEX = middle + (COLOR.rgb * 2.0 - 1.0) * width * sign(UV.x);
		// down onto the land, leaning with it
		vec2 grid = clamp(root.xz + 128.0, vec2(0.0), vec2(255.99));
		ivec2 cell = ivec2(grid);
		vec2 f = grid - vec2(cell);
		float a = texelFetch(heights, cell, 0).r;
		float b = texelFetch(heights, cell + ivec2(1, 0), 0).r;
		float c = texelFetch(heights, cell + ivec2(0, 1), 0).r;
		float d = texelFetch(heights, cell + ivec2(1, 1), 0).r;
		vec2 rise = vec2(mix(b - a, d - c, f.y), mix(c - a, d - b, f.x));
		vec3 offset = turn * VERTEX * keep;
		push.y += mix(mix(a, b, f.x), mix(c, d, f.x), f.y) - root.y - 0.015 + dot(rise, offset.xz);
		float green = clamp(cover.b * 1.15 + (random2 - 0.5) * 0.5 + (patches - 0.55) * 0.5, 0.0, 1.0);
		float straw = smoothstep(0.45, 0.8, noise(root.xz * 0.055 + 7.0) + (random - 0.5) * 0.35);
		if (!tall) {   // the low growth between the tall grass and the paths is rusty
			base *= color_low;
			tip *= color_low;
			straw *= 0.25;
		}
		base = mix(mix(base, color_straw, straw * 0.7), color_green, green);
		tip = mix(mix(tip, color_straw * 1.15, straw), color_green * vec3(2.0, 1.7, 2.1), green);
	}
	float along = planted ? clamp(height / 0.55, 0.0, 1.0) : min(UV.y, 1.0);
	leaf_tone = mix(mix(base, vec3(0.03, 0.04, 0.012), planted ? 0.42 : 0.26), mix(base, tip, 0.65), along);
	if (ears) {
		leaf_tone = mix(leaf_tone, color_ear * mix(0.85, 1.15, random), COLOR.r);
	}

	vec2 wind = wind_gust.xy;
	float gust = noise(root.xz * 0.11 - wind * wind_gust.w * 0.55) * wind_gust.z;
	float flutter = sin(TIME * (2.6 + random * 1.6) + random * 40.0 + VERTEX.x * 9.0) * 0.18;
	vec2 lean = wind * bend * (gust * gust * 1.9 - 0.35 + flutter * (0.3 + gust));
	if (!planted) {
		lean += (vec2(noise(root.xz * 1.3 + 21.0), noise(root.xz * 1.3 + 57.0)) - 0.5) * vec2(0.45, 0.8);
	}
	float near;
	float near2;
	lean += step_aside(root.xz, walker, near);
	lean += step_aside(root.xz, walker_2, near2);
	near = max(near, near2);
	float lever = height * height * (1.0 / (0.35 + height));
	push += vec3(lean.x, -dot(lean, lean) * 0.6 - near * 0.25, lean.y) * lever * keep;
	VERTEX = VERTEX * keep + (transpose(turn) * push) / size2;
	NORMAL = normalize(mix(NORMAL, transpose(turn) * vec3(0.0, 1.0, 0.0), planted ? 0.3 : 0.92));
}

void fragment() {
	vec3 tone = leaf_tone * vec3(1.03, 1.12, 1.32);   // gold rather than orange in this light
	ALBEDO = tone * (1.0 - see_through);
	ROUGHNESS = 0.85;
	SPECULAR = 0.06;
	AO = shade;   // deep in the grass little of the sky is seen, so shadows stay shadows
	AO_LIGHT_AFFECT = 0.0;
	BACKLIGHT = tone * see_through * 1.5;
}
