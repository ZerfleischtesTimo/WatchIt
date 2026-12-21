// Gemeinsame Hilfen fuer Boden und Gras: Zufall je Zelle, Dreiecksraster, weiches Rauschen (ohne Textur).

float gc_hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

// Gleichseitiges Dreiecksraster ueber Welt-XZ mit Kantenlaenge size. Rueckgabe: xy = Rautenindex, z = Haelfte (0/1).
// center = Schwerpunkt des Dreiecks in Welt-XZ.
vec3 gc_tri(vec2 xz, float size, out vec2 center) {
	vec2 q = vec2(xz.x - xz.y * 0.57735, xz.y * 1.154701) / size;
	vec2 i = floor(q);
	vec2 f = q - i;
	float up = step(1.0, f.x + f.y);
	vec2 c = i + mix(vec2(1.0 / 3.0), vec2(2.0 / 3.0), up);
	center = vec2(c.x + c.y * 0.5, c.y * 0.866025) * size;
	return vec3(i, up);
}

// Eindeutiger Schluessel eines Dreiecks fuer gc_hash.
vec2 gc_key(vec3 id) {
	return id.xy * 2.0 + id.z;
}

float gc_vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(gc_hash(i), gc_hash(i + vec2(1.0, 0.0)), f.x),
		mix(gc_hash(i + vec2(0.0, 1.0)), gc_hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
