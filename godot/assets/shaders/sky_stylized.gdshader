// Himmel: Verlauf Zenit -> Horizont, warmes Glutband auf der Sonnenseite, Scheibe mit Hof, Haufenwolken mit Licht- und
// Schattenseite (Dichte ein Stueck Richtung Gestirn abgetastet), Sterne.
// Farben setzt DayLight aus data/daylight.json. Fuer die Umgebungs-Beleuchtung (Cubemap) nur der Verlauf.
shader_type sky;

uniform vec3 top_color : source_color = vec3(0.55, 0.62, 0.8);
uniform vec3 horizon_color : source_color = vec3(0.98, 0.76, 0.58);
uniform vec3 cloud_color : source_color = vec3(1.0, 0.86, 0.74);
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform float cloud_cover = 0.42;
uniform float cloud_veil = 0.0; // Nebel: die Wolken verschwimmen im Himmel
uniform float cloud_scale = 0.12;
uniform vec2 cloud_offset = vec2(0.0);
uniform float stars = 0.0;
uniform vec3 glow_color : source_color = vec3(1.0, 0.6, 0.3); // Glut um die tiefe Sonne
uniform float glow = 0.0;

float cloud_density(vec2 uv) {
	vec2 warp = texture(noise_tex, uv * 0.6 + vec2(0.13, 0.57)).rg - 0.5;
	uv += warp * 0.10;
	float n = texture(noise_tex, uv).r * 0.56 + texture(noise_tex, uv * 2.3 + vec2(0.31, 0.17)).r * 0.26;
	return n + texture(noise_tex, uv * 5.3 + vec2(0.71, 0.43)).r * 0.12 + texture(noise_tex, uv * 11.0).r * 0.06;
}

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
		// Glutband: am Horizont breit um die Sonne, nach oben schnell duenner. Dazu der Hof.
		vec2 flat_dir = normalize(EYEDIR.xz + vec2(1e-5));
		float side = dot(flat_dir, normalize(LIGHT0_DIRECTION.xz + vec2(1e-5))) * 0.5 + 0.5;
		col = mix(col, glow_color, glow * pow(side, 3.0) * exp(-up * 5.5) * 0.85);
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
			vec2 uv = EYEDIR.xz / (y + 0.16) * cloud_scale + cloud_offset;
			float n = cloud_density(uv);
			float thr = 0.86 - cloud_cover * 0.75;
			mask = smoothstep(thr, thr + 0.09, n) * smoothstep(0.02, 0.16, y);
			// Licht: Wo Richtung Gestirn weniger Wolke steht, ist der Rand hell; dicke Stellen sind unten dunkel.
			vec2 to_light = normalize(LIGHT0_DIRECTION.xz + vec2(1e-5)) * cloud_scale * 0.16;
			float lee = clamp((n - cloud_density(uv + to_light)) * 5.0 + 0.5, 0.0, 1.0);
			float thick = smoothstep(thr + 0.04, thr + 0.26, n);
			vec3 shade = mix(cloud_color * 0.62, mix(top_color, horizon_color, 0.45), 0.5);
			vec3 cc = mix(shade, cloud_color * 1.06, clamp(lee * 1.05 - thick * 0.38 + 0.18, 0.0, 1.0));
			cc = mix(cc, glow_color * 1.1, glow * side * lee * exp(-up * 2.2) * 0.6);
			cc += LIGHT0_COLOR * pow(d, 8.0) * (1.0 - thick) * 0.45 * lit;
			// Ferne Wolken versinken im Dunst des Horizonts.
			cc = mix(cc, col, exp(-up * 7.0) * 0.55);
			col = mix(col, cc, mask * 0.95 * (1.0 - cloud_veil));
		}
		// Scheibe zuletzt, Wolken verdecken sie.
		col += LIGHT0_COLOR * smoothstep(0.99955, 0.9997, d) * lit * (1.0 - mask) * (1.0 - cloud_veil) * 1.5;
	}
	COLOR = col;
}
