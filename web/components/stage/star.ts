import {
  AmbientLight,
  Color,
  DirectionalLight,
  ExtrudeGeometry,
  Group,
  Mesh,
  MeshBasicMaterial,
  MeshPhysicalMaterial,
  NeutralToneMapping,
  Path,
  PlaneGeometry,
  PMREMGenerator,
  Scene,
  Shape,
  Vector2,
  Vector3,
  type Texture,
  type WebGLRenderer,
} from "three";
import type { MascotState } from "@shared/mascot";
import { pieces } from "./pieces";
import { Spring } from "./spring";

const TURN = Math.PI / 3; // the star repeats every 60 degrees
const DEPTH = 0.07;

type Ring = "center" | "inner" | "stars" | "outer";

interface Part {
  mesh: Mesh;
  ring: Ring;
  angle: number;
  radius: number;
  /** The direction along the ring. A piece opens by turning around it. */
  axis: Vector3;
}

/** Satin enamel and brushed silver: deep colors with soft edges of light. */
const materials = () => ({
  red: new MeshPhysicalMaterial({ color: new Color("#b00f2a"), roughness: 0.58, sheen: 0.3, sheenRoughness: 0.6, sheenColor: new Color("#ff8a94") }),
  blue: new MeshPhysicalMaterial({ color: new Color("#1a3c98"), roughness: 0.58, sheen: 0.3, sheenRoughness: 0.6, sheenColor: new Color("#8db0ff") }),
  silver: new MeshPhysicalMaterial({ color: new Color("#cdd6e6"), roughness: 0.5, metalness: 0.35 }),
});

/** Makes the flat front of a piece catch light like a gently domed stone. */
function dome(geometry: ExtrudeGeometry) {
  const { position, normal } = geometry.attributes;
  const direction = new Vector3();
  for (let index = 0; index < normal.count; index++) {
    if (normal.getZ(index) < 0.99) continue;
    direction.set(position.getX(index) * 1.7, position.getY(index) * 1.7, 1).normalize();
    normal.setXYZ(index, direction.x, direction.y, direction.z);
  }
}

/** One thought: the star opens, its rings turn one step, and it closes again. */
const THOUGHT_SECONDS = 3.6;

const clamp = (value: number) => Math.min(1, Math.max(0, value));
const smooth = (value: number) => {
  const x = clamp(value);
  return x * x * x * (x * (x * 6 - 15) + 10);
};

/**
 * The AUBH star as 31 solid pieces.
 *
 * Its movement comes from the canopy on campus. While Faris thinks, the pieces
 * tilt open like roof panels that let light through, and the two rings turn
 * against each other by one step of the pattern. Every thought ends as the
 * whole logo, and all pieces of a ring move together, so it is always a star.
 */
export class Star {
  readonly scene = new Scene();
  readonly group = new Group();

  /** 0 to 1: how much of each behavior is visible. */
  private thinking = new Spring(0, 0, 5);
  private listening = new Spring(0, 0, 7);
  private unsure = new Spring(0, 0, 5);
  private gathered = new Spring(0, 1, 3.4);
  private level = new Spring(0, 0, 16);
  private lock = new Spring(0, 0, 9);
  private outerTurn = new Spring(0, 0, 5);
  private innerTurn = new Spring(0, 0, 5);

  private material = materials();
  private parts: Part[] = [];
  /** 0 to 1 within one thought. The light in the canopy follows it. */
  thought = 0;
  private turns = 0;
  private spin = 0;
  private clock = 0;
  private state: MascotState = "idle";

  constructor() {
    const { material } = this;
    for (const piece of pieces) {
      const outline = piece.rings[0].map(([x, y]) => new Vector2(x, y));
      const center = outline
        .reduce((sum, point) => sum.add(point), new Vector2())
        .divideScalar(outline.length);
      const radius = center.length();
      if (radius < 0.05) center.set(0, 0);

      const shape = new Shape(outline.map((point) => point.clone().sub(center)));
      shape.holes = piece.rings
        .slice(1)
        .map((ring) => new Path(ring.map(([x, y]) => new Vector2(x, y).sub(center))));

      const bevel = piece.color === "silver" ? 0.009 : 0.016;
      const geometry = new ExtrudeGeometry(shape, {
        depth: piece.color === "silver" ? DEPTH * 0.55 : DEPTH,
        bevelSize: bevel,
        bevelThickness: bevel,
        bevelOffset: -bevel,
        bevelSegments: 3,
      });
      dome(geometry);
      const mesh = new Mesh(geometry, material[piece.color]);
      const angle = Math.atan2(center.y, center.x);
      const ring: Ring =
        radius < 0.05 ? "center" : piece.color === "silver" ? "stars" : radius > 0.7 ? "outer" : "inner";
      this.parts.push({
        mesh,
        ring,
        angle,
        radius: ring === "center" ? 0 : radius,
        axis: new Vector3(-Math.sin(angle), Math.cos(angle), 0),
      });
      this.group.add(mesh);
    }
    this.scene.add(this.group);

    const key = new DirectionalLight("#ffffff", 1.5);
    key.position.set(-2.5, 4, 5);
    const rim = new DirectionalLight("#9dbdff", 0.8);
    rim.position.set(4, -1, 3);
    this.scene.add(key, rim, new AmbientLight("#c9d8ff", 0.35));
  }

  /** Soft light panels around the star. They give the edges their highlights. */
  light(renderer: WebGLRenderer): Texture {
    const room = new Scene();
    const panel = (color: string, strength: number, width: number, height: number, at: [number, number, number]) => {
      const mesh = new Mesh(
        new PlaneGeometry(width, height),
        new MeshBasicMaterial({ color: new Color(color).multiplyScalar(strength), side: 2 }),
      );
      mesh.position.set(...at);
      mesh.lookAt(0, 0, 0);
      room.add(mesh);
    };
    room.background = new Color("#0b1226");
    panel("#ffffff", 4.6, 8, 3.2, [-2, 6, 3]);
    panel("#dbe7ff", 2.6, 1.4, 6, [-6, 0.5, 2.5]);
    panel("#7fa6ff", 2.2, 1.6, 6, [6, 0, 2]);
    panel("#ff6a5c", 1.6, 7, 1.4, [0, -6, 2.5]);
    const generator = new PMREMGenerator(renderer);
    const texture = generator.fromScene(room, 0.03).texture;
    generator.dispose();
    renderer.toneMapping = NeutralToneMapping;
    return texture;
  }

  setState(state: MascotState) {
    if (state === this.state) return;
    // The pieces meet again a little past their place, like a lock closing.
    if (this.state === "thinking") this.lock.velocity = 2.4;
    if (state === "thinking") {
      this.thought = 0;
      this.turns = Math.round(this.outerTurn.target / TURN);
    }
    this.state = state;
    this.thinking.target = state === "thinking" ? 1 : 0;
    this.listening.target = state === "listening" ? 1 : 0;
    this.unsure.target = state === "unsure" ? 1 : 0;
  }

  setOpacity(opacity: number) {
    for (const material of Object.values(this.material)) {
      material.transparent = opacity < 1;
      material.opacity = opacity;
    }
  }

  setLevel(level: number) {
    this.level.target = level;
  }

  /** Starts with the pieces apart, so they gather into the logo. */
  gather() {
    this.gathered.value = 0;
    this.gathered.velocity = 0;
  }

  /** True when every piece is at rest. The slow turn does not count. */
  get settled() {
    return [this.thinking, this.listening, this.unsure, this.gathered, this.level, this.lock, this.outerTurn, this.innerTurn].every(
      (spring) => spring.resting,
    );
  }

  step(seconds: number, still: boolean) {
    const think = still ? 0 : this.thinking.step(seconds);
    const listen = this.listening.step(seconds);
    const unsure = this.unsure.step(seconds);
    const level = this.level.step(seconds);
    const lock = this.lock.step(seconds);
    if (still) this.gathered.jump(1);
    const apart = 1 - this.gathered.step(seconds);

    this.clock += seconds;
    if (!still) this.spin += seconds * (0.06 + 0.04 * think) * (1 - 0.7 * unsure);

    // Each thought turns the rings by one step. If the answer comes earlier,
    // the springs finish the step, so the logo is always whole at rest.
    if (this.state === "thinking" && !still) {
      this.thought += seconds / THOUGHT_SECONDS;
      if (this.thought >= 1) {
        this.thought -= 1;
        this.turns += 1;
      }
      const turn = (this.turns + smooth((this.thought - 0.04) / 0.92)) * TURN;
      this.outerTurn.follow(turn, seconds);
      this.innerTurn.follow(-turn, seconds);
    } else {
      this.outerTurn.target = Math.ceil(this.outerTurn.target / TURN - 0.02) * TURN;
      this.innerTurn.target = -this.outerTurn.target;
      this.outerTurn.step(seconds);
      this.innerTurn.step(seconds);
    }
    const outerTurn = this.outerTurn.value;
    const innerTurn = this.innerTurn.value;

    for (const part of this.parts) {
      const { mesh, ring, angle, axis } = part;
      const outside = ring === "outer" || ring === "stars";
      const turn = ring === "center" ? -innerTurn : outside ? outerTurn : innerTurn;

      // The inner ring opens first and the outer ring follows.
      const time = this.thought - (outside ? 0.07 : 0);
      const open = think * smooth(time / 0.46) * smooth((0.93 - time) / 0.46);

      const breath = listen * 0.018 + level * (outside ? 0.2 : 0.09);
      const drift = apart * apart * (0.5 + part.radius * 0.9);
      const radius = part.radius * (1 + breath + lock * 0.06) + open * (outside ? 0.12 : -0.015) + drift;

      const at = angle + turn + apart * apart * (outside ? -0.9 : 0.9);
      mesh.position.set(
        ring === "center" ? 0 : Math.cos(at) * radius,
        ring === "center" ? 0 : Math.sin(at) * radius,
        open * (outside ? -0.05 : 0.12) + breath * 0.6 - lock * 0.1 - DEPTH / 2 + apart * (outside ? 0.9 : -0.6),
      );
      mesh.quaternion.setFromAxisAngle(Z, turn + apart * apart * 1.2);
      if (ring !== "center") {
        // The outline keeps its own angle, so the piece opens around the ring.
        ROTATION.setFromAxisAngle(axis, open * (outside ? -0.42 : 0.6) + apart * 1.5 + unsure * (outside ? 0.26 : 0));
        mesh.quaternion.multiply(ROTATION);
      }
    }

    this.group.rotation.set(
      -0.07 + Math.sin(this.clock * 0.42) * 0.045 - unsure * 0.16,
      -0.2 + Math.sin(this.clock * 0.31) * 0.09,
      this.spin,
      "YXZ",
    );
    const size = 1 - 0.14 * apart;
    this.group.scale.setScalar(size);
  }
}

const Z = new Vector3(0, 0, 1);
const ROTATION = new Mesh().quaternion.clone();
