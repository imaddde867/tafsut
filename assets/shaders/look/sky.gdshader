shader_type sky;
// A photographed sky, turned so its sun (or moon) sits where our light is, sinking into haze.

uniform sampler2D panorama : source_color, filter_linear, repeat_enable;
uniform vec3 sun_direction = vec3(0.0, 0.0, -1.0);
uniform float sun_in_picture = 0.5996;   // how far across the picture its sun is, 0 to 1
uniform float brightness = 0.42;
uniform float saturation = 0.9;
uniform vec3 haze_color = vec3(0.60, 0.37, 0.21);
uniform vec3 sun_haze_color = vec3(1.15, 0.62, 0.27);
uniform float haze_strength = 0.93;
uniform vec3 ground_color = vec3(0.14, 0.085, 0.035);
uniform float haze_top = 0.42;           // height on the sky where the haze ends, 0 to 1
uniform vec3 tint = vec3(1.0);
uniform float brightest = 3.0;
uniform vec3 disc_color = vec3(1.0, 0.72, 0.42);
uniform float lift = 0.0;                // looks higher into the picture, past the mountains photographed with it
uniform float disc = 1.0;                // how strongly the sun itself is drawn

void sky() {
	float turn = atan(EYEDIR.x, -EYEDIR.z) - atan(sun_direction.x, -sun_direction.z);
	vec2 uv = vec2(sun_in_picture + turn / TAU, atan(length(EYEDIR.xz), EYEDIR.y * (lift > 0.0 ? 0.95 : 1.0) + lift) / PI);
	vec3 picture = textureLod(panorama, uv, 0.0).rgb * brightness;
	picture = mix(vec3(max(picture.r, max(picture.g, picture.b))), picture, saturation);
	picture = min(picture * tint, vec3(brightest));
	float facing = max(dot(EYEDIR, sun_direction), 0.0);
	float haze = haze_strength * (1.0 - smoothstep(0.0, haze_top, EYEDIR.y));
	vec3 color = mix(picture, mix(haze_color, sun_haze_color, pow(facing, 6.0)), haze);
	if (!AT_CUBEMAP_PASS) {   // the disc itself must not light the land a second time
		color += disc * disc_color * (16.0 * pow(facing, 1800.0) + 0.5 * pow(facing, 60.0));
	}
	if (AT_CUBEMAP_PASS) {   // from below comes only what the dry ground throws back
		color = mix(color, ground_color, smoothstep(0.02, -0.08, EYEDIR.y));
	}
	COLOR = color;
}
