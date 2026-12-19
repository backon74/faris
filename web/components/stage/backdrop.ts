import {
  LinearFilter,
  Mesh,
  OrthographicCamera,
  PlaneGeometry,
  Scene,
  ShaderMaterial,
  TextureLoader,
  Vector2,
  Vector3,
  type Texture,
} from "three";

const FRAGMENT = `
precision highp float;
varying vec2 at;
uniform sampler2D entrance, canopy;
uniform vec2 screen, shift;
uniform vec3 star;        // x, y (0 to 1) and radius (of the height)
uniform float inside, side, dim, wave, light, glow;

vec2 cover(vec2 p, float zoom) {
  float wide = screen.x / screen.y, image = 1.6;
  vec2 fit = wide > image ? vec2(1.0, image / wide) : vec2(wide / image, 1.0);
  return (p - 0.5) * fit / zoom + 0.5;
}
float noise(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

void main() {
  vec2 p = at + shift;
  vec2 q = p;
  if (side < 0.0) q.x = 1.0 - q.x;
  // Walking in: the entrance grows past the camera while the hall comes closer.
  vec3 first = texture2D(entrance, cover(q, 1.04 + inside * 0.42)).rgb;
  vec3 second = texture2D(canopy, cover(p, 0.94 + inside * 0.1 + 0.06)).rgb;
  vec3 color = mix(first, second, smoothstep(0.12, 0.88, inside));

  // Light runs through the roof from the far end toward the student.
  vec2 ray = (at - vec2(0.5, 0.46)) * vec2(screen.x / screen.y, 1.0);
  float band = exp(-pow((length(ray) - wave) / 0.3, 2.0));
  // It stays below the header, so the words there are readable.
  float roof = smoothstep(0.40, 0.62, at.y) * (1.0 - 0.9 * smoothstep(0.74, 0.92, at.y));
  color += color * band * light * (0.12 + 0.75 * roof);

  // The header and the question box stay readable at every moment.
  color *= dim * (1.0 - 0.5 * smoothstep(0.82, 1.0, at.y));
  float near = length((at - star.xy) * vec2(screen.x / screen.y, 1.0)) / max(star.z, 0.001);
  color += (vec3(0.05, 0.14, 0.42) * exp(-near * 1.5) + vec3(0.30, 0.02, 0.06) * exp(-near * 2.1)) * glow;
  gl_FragColor = vec4(color + (noise(gl_FragCoord.xy) - 0.5) / 200.0, 1.0);
}`;

/** The canopy behind everything, from two places. Drawn as one rectangle. */
export class Backdrop {
  readonly scene = new Scene();
  readonly camera = new OrthographicCamera(-1, 1, 1, -1, 0, 1);
  readonly uniforms = {
    entrance: { value: null as Texture | null },
    canopy: { value: null as Texture | null },
    screen: { value: new Vector2(1, 1) },
    shift: { value: new Vector2() },
    star: { value: new Vector3(0.5, 0.5, 0.3) },
    inside: { value: 0 },
    side: { value: 1 },
    dim: { value: 1 },
    wave: { value: 0 },
    light: { value: 0 },
    glow: { value: 0 },
  };

  constructor() {
    const material = new ShaderMaterial({
      uniforms: this.uniforms,
      vertexShader: "varying vec2 at; void main() { at = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }",
      fragmentShader: FRAGMENT,
      depthTest: false,
      depthWrite: false,
    });
    this.scene.add(new Mesh(new PlaneGeometry(2, 2), material));
  }

  async load() {
    const width = Math.min(window.innerWidth, window.innerHeight * 1.6) > 1200 ? 2240 : 1200;
    const loader = new TextureLoader();
    const [entrance, canopy] = await Promise.all(
      ["entrance", "canopy"].map((name) => loader.loadAsync(`/scene/${name}-${width}.webp`)),
    );
    for (const texture of [entrance, canopy]) {
      texture.minFilter = LinearFilter;
      texture.generateMipmaps = false;
    }
    this.uniforms.entrance.value = entrance;
    this.uniforms.canopy.value = canopy;
  }
}
