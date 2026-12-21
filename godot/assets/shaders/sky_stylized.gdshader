// Himmel: Verlauf Zenit -> Horizont, Sonnen-/Mondscheibe mit Hof, flache Wolkenbaenke in zwei Toenen, Sterne.
// Farben setzt DayLight aus data/daylight.json. Fuer die Umgebungs-Beleuchtung (Cubemap) nur der Verlauf.
shader_type sky;

uniform vec3 top_color : source_color = vec3(0.55, 0.62, 0.8);
uniform vec3 horizon_color : source_color = vec3(0.98, 0.76, 0.58);
uniform vec3 cloud_color : source_color = vec3(1.0, 0.86, 0.74);
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform float cloud_cover = 0.42;
uniform float cloud_scale = 0.12;
uniform vec2 cloud_offset = vec2(0.0);
uniform float stars = 0.0;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

void sky() {
	float y = EYEDIR.y;
	float up = clamp(y, 0.0, 1.0);
	vec3 col = mix(top_color, horizon_color, pow(1.0 - up, 4.0));
	if (!AT_CUBEMAP_PASS) {
		float d = max(dot(normalize(EYEDIR), LIGHT0_DIRECTION), 0.0);
		float lit = smoothstep(0.02, 0.12, LIGHT0_ENERGY);
		// Hof um das Gestirn, nahe am Horizont breiter (Dunst).
		col += LIGHT0_COLOR * (pow(d, 14.0) * 0.22 + pow(d, 160.0) * 0.5) * lit * min(LIGHT0_ENERGY, 1.0);

		if (stars > 0.0 && y > 0.0) {
			vec2 suv = vec2(atan(EYEDIR.x, EYEDIR.z), asin(up)) * 70.0;
			vec2 cell = floor(suv);
			float h = hash(cell);
			vec2 o = vec2(hash(cell + 3.1), hash(cell + 7.7));
			float s = smoothstep(0.09, 0.0, length(fract(suv) - o)) * step(0.965, h);
			col += vec3(0.9, 0.93, 1.0) * s * stars * smoothstep(0.02, 0.25, y);
		}

		float mask = 0.0;
		if (y > 0.0) {
			vec2 uv = EYEDIR.xz / (y + 0.1) * cloud_scale + cloud_offset;
			float n = texture(noise_tex, uv).r * 0.7 + texture(noise_tex, uv * 2.7 + vec2(0.31, 0.17)).r * 0.3;
			float thr = 1.0 - cloud_cover;
			mask = smoothstep(thr, thr + 0.035, n) * smoothstep(0.015, 0.2, y);
			// Zwei Toene: Kern heller, Rand und Unterseite dunkler, zum Gestirn hin aufgehellt.
			float core = smoothstep(thr + 0.05, thr + 0.11, n);
			vec3 shade = mix(cloud_color * 0.8, mix(top_color, horizon_color, 0.5), 0.35);
			vec3 cc = mix(shade, cloud_color, core);
			cc += LIGHT0_COLOR * pow(d, 6.0) * 0.25 * lit;
			col = mix(col, cc, mask * 0.92);
		}
		// Scheibe zuletzt, Wolken verdecken sie.
		col += LIGHT0_COLOR * smoothstep(0.99955, 0.9997, d) * lit * (1.0 - mask) * 1.5;
	}
	COLOR = col;
}
