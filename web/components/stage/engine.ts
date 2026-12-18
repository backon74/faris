import { PerspectiveCamera, Vector3, WebGLRenderer, type Texture } from "three";
import type { MascotState } from "@shared/mascot";
import { Backdrop } from "./backdrop";
import { Spring } from "./spring";
import { Star } from "./star";

/**
 * splash and panel: at the entrance. start, think and chat: inside, under the
 * canopy. In "think" Faris works on a question; in "chat" the answer is there.
 */
export type View = "splash" | "panel" | "start" | "think" | "chat";

const FIELD_OF_VIEW = 26;
/** Space for the pieces when they open, as a share of the star's size. */
const ROOM = 1.5;

interface SmallStar {
  canvas: HTMLCanvasElement;
  context: CanvasRenderingContext2D;
  live: boolean;
  visible: boolean;
  drawn: boolean;
}

/**
 * Draws the canopy and the star. One loop moves everything, and it stops when
 * the page is hidden or nothing on it needs to move.
 */
export class Engine {
  private renderer: WebGLRenderer;
  private smallRenderer: WebGLRenderer | null = null;
  /** A texture belongs to one renderer, so each has its own. */
  private reflections: Texture;
  private smallReflections: Texture | null = null;
  private backdrop = new Backdrop();
  private star = new Star();
  private camera = new PerspectiveCamera(FIELD_OF_VIEW, 1, 0.1, 100);
  private smallCamera = new PerspectiveCamera(FIELD_OF_VIEW, 1, 0.1, 100);
  private smallStars = new Set<SmallStar>();

  private x = new Spring(0, 0, 5.4);
  private y = new Spring(0, 0, 5.4);
  private size = new Spring(1, 1, 5.4);
  private shown = new Spring(0, 1, 7);
  private inside = new Spring(0, 0, 3.6);
  private dim = new Spring(1, 1, 4);
  private light = new Spring(0, 0, 4);
  private pointerX = new Spring(0, 0, 4);
  private pointerY = new Spring(0, 0, 4);

  private view: View = "splash";
  private state: MascotState = "idle";
  private side = 1;
  private anchor: HTMLElement | null = null;
  private still: boolean;
  private last = 0;
  private request = 0;
  private placed = false;
  private started = false;
  private quality = 1;
  private frameTimes: number[] = [];
  /** The time of a frame before the last change of quality. */
  private lastPace = Infinity;
  private paceChecked = false;
  private abort = new AbortController();

  constructor(private canvas: HTMLCanvasElement) {
    this.renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
    this.renderer.autoClear = false;
    this.reflections = this.star.light(this.renderer);

    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    this.still = motion.matches;
    const { signal } = this.abort;
    motion.addEventListener("change", () => { this.still = motion.matches; this.wake(); }, { signal });
    window.addEventListener("resize", () => this.resize(), { signal });
    document.addEventListener("visibilitychange", () => this.wake(), { signal });
    if (window.matchMedia("(pointer: fine)").matches) {
      window.addEventListener(
        "pointermove",
        (event) => {
          if (this.still) return;
          this.pointerX.target = event.clientX / window.innerWidth - 0.5;
          this.pointerY.target = event.clientY / window.innerHeight - 0.5;
          this.wake();
        },
        { signal, passive: true },
      );
    }
  }

  async start() {
    await this.backdrop.load();
    if (this.abort.signal.aborted) return;
    // Setting up the small star takes a moment. Doing it here keeps the flight
    // to the first answer free of a pause.
    this.smallRenderer = this.createSmallRenderer();
    this.renderSmall(this.smallRenderer, 64);
    this.started = true;
    this.star.gather();
    this.resize();
  }

  dispose() {
    this.abort.abort();
    cancelAnimationFrame(this.request);
    this.renderer.dispose();
    this.smallRenderer?.dispose();
  }

  set(view: View, state: MascotState, rightToLeft: boolean) {
    if (view === "think" && this.view === "chat") this.placed = false; // It gathers again.
    this.view = view;
    this.state = state;
    this.side = rightToLeft ? -1 : 1;
    this.star.setState(state);
    this.aim();
    this.wake();
  }

  setLevel(level: number) {
    this.star.setLevel(level);
  }

  /** The corner of the newest answer card. The star flies there. */
  setAnchor(element: HTMLElement | null) {
    this.anchor = element;
    this.aim();
    this.wake();
  }

  addSmallStar(canvas: HTMLCanvasElement, live: boolean) {
    const context = canvas.getContext("2d");
    if (!context) return () => {};
    const entry: SmallStar = { canvas, context, live, visible: true, drawn: false };
    this.smallStars.add(entry);
    const observer = new IntersectionObserver(([change]) => {
      entry.visible = change.isIntersecting;
      this.wake();
    });
    observer.observe(canvas);
    this.wake();
    return () => {
      observer.disconnect();
      this.smallStars.delete(entry);
    };
  }

  private resize() {
    for (const entry of this.smallStars) entry.drawn = false;
    const { innerWidth: width, innerHeight: height } = window;
    this.renderer.setPixelRatio(this.pixelRatio);
    this.renderer.setSize(width, height, false);
    this.backdrop.uniforms.screen.value.set(width, height);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.aim();
    this.placed = false;
    this.wake();
  }

  /** Where the star belongs now, in pixels from the top left. */
  private aim() {
    const { innerWidth: width, innerHeight: height } = window;
    const narrow = width <= 860;
    const full = narrow ? Math.min(height * 0.46, width * 0.84) : Math.min(height * 0.64, width * 0.44);
    let [x, y, size, shown] = [width / 2, height * (narrow ? 0.29 : 0.36), full * (narrow ? 0.56 : 0.5), 1];

    if (this.view === "splash") {
      [x, y, size] = [width * (0.5 + this.side * (narrow ? 0.08 : 0.215)), height * (narrow ? 0.31 : 0.43), full];
    } else if (this.view === "panel") {
      [x, y, size] = [width * (0.5 + this.side * (narrow ? 0 : 0.255)), height * (narrow ? 0.13 : 0.47), full * (narrow ? 0.4 : 0.92)];
      if (narrow) shown = 0;
    } else if (this.view === "think") {
      [y, size] = [height * 0.46, full * (narrow ? 0.62 : 0.6)];
    } else if (this.view === "chat" && this.anchor?.isConnected) {
      const box = this.anchor.getBoundingClientRect();
      [x, y, size, shown] = [box.left + box.width / 2, box.top + box.height / 2, box.width / ROOM, 0];
    } else if (this.view === "chat") {
      shown = 0;
    }
    this.x.target = x;
    this.y.target = y;
    this.size.target = size;
    this.shown.target = shown;
    // The flight to an answer is quicker than the walk through the hall.
    for (const spring of [this.x, this.y, this.size]) spring.speed = this.view === "chat" ? 7.5 : 5.4;
    this.inside.target = this.view === "splash" || this.view === "panel" ? 0 : 1;
    this.dim.target = this.view === "chat" ? 0.62 : this.view === "panel" ? 0.72 : this.view === "think" ? 0.8 : 1;
    this.light.target = this.state === "thinking" ? 1 : 0;
  }

  private wake() {
    if (!this.started || this.request || document.hidden) return;
    this.last = performance.now();
    this.request = requestAnimationFrame(this.frame);
  }

  private frame = (now: number) => {
    this.request = 0;
    if (document.hidden) return;
    this.keepSmooth(now - this.last);
    // A long gap, such as a busy page, must not make anything jump.
    const seconds = Math.min((now - this.last) / 1000, 1 / 30);
    this.last = now;

    // The card may still scroll while the star flies to it.
    if (this.anchor && this.shown.value > 0.004) this.aim();
    const springs = [this.x, this.y, this.size, this.shown, this.inside, this.dim, this.light, this.pointerX, this.pointerY];
    if (!this.placed || this.still) {
      for (const spring of [this.x, this.y, this.size, ...(this.still ? [this.inside, this.dim, this.shown] : [])]) {
        spring.jump(spring.target);
      }
      if (!this.placed && this.view === "think") this.star.gather();
      this.placed = true;
    }
    for (const spring of springs) spring.step(seconds);
    this.star.step(seconds, this.still);

    const bigStar = this.shown.value > 0.004 || this.shown.target > 0;
    const moving = springs.some((spring) => !spring.resting) || this.state === "thinking";
    if (bigStar || moving) this.drawStage(bigStar);
    const small = this.drawSmallStars();

    // With reduced motion nothing turns, so one picture is enough.
    const turning = (bigStar || small) && !this.still;
    if (turning || moving || !this.star.settled) {
      this.request = requestAnimationFrame(this.frame);
    }
  };

  /**
   * On a slow graphics card, fewer pixels look better than missed frames. Some
   * browsers limit the frame rate themselves. Fewer pixels do not help there,
   * so the picture goes back to full sharpness.
   */
  private keepSmooth(milliseconds: number) {
    if (this.paceChecked || milliseconds > 250) return;
    this.frameTimes.push(milliseconds);
    if (this.frameTimes.length < 45) return;
    const pace = this.frameTimes.sort((a, b) => a - b)[22];
    this.frameTimes = [];
    if (pace < 22) return;
    if (pace > this.lastPace * 0.85) {
      this.quality = 1;
      this.paceChecked = true;
    } else {
      this.lastPace = pace;
      this.quality -= 0.25;
      this.paceChecked = this.quality <= 0.5;
    }
    this.renderer.setPixelRatio(this.pixelRatio);
    this.renderer.setSize(window.innerWidth, window.innerHeight, false);
  }

  private get pixelRatio() {
    return Math.min(window.devicePixelRatio, 2) * this.quality;
  }

  private drawStage(bigStar: boolean) {
    const { innerWidth: width, innerHeight: height } = window;
    const u = this.backdrop.uniforms;
    // The light runs through the roof once in every thought.
    const wave = -0.35 + this.star.thought * 2;
    u.inside.value = this.inside.value;
    u.side.value = this.side;
    u.dim.value = this.dim.value;
    u.wave.value = wave;
    u.light.value = this.still ? 0 : this.light.value;
    u.shift.value.set(this.pointerX.value * 0.012, -this.pointerY.value * 0.012);
    u.star.value.set(this.x.value / width, 1 - this.y.value / height, this.size.value / height);
    u.glow.value = this.shown.value * 0.6;

    this.renderer.clear();
    this.renderer.render(this.backdrop.scene, this.backdrop.camera);

    if (!bigStar) return;
    // One unit in the scene is the radius of the star.
    const unit = this.size.value / 2;
    const distance = height / 2 / unit / Math.tan((FIELD_OF_VIEW * Math.PI) / 360);
    this.camera.position.set(0, 0, distance);
    this.camera.near = distance * 0.2;
    this.camera.far = distance * 3;
    this.camera.updateProjectionMatrix();
    POSITION.set(
      (this.x.value - width / 2 + this.pointerX.value * 26) / unit,
      (height / 2 - this.y.value - this.pointerY.value * 20) / unit,
      0,
    );
    this.star.group.position.copy(POSITION);
    this.star.setOpacity(Math.min(1, this.shown.value * 1.6));
    this.star.scene.environment = this.reflections;
    this.renderer.render(this.star.scene, this.camera);
  }

  /** The stars inside the page share one hidden renderer and the same pose. */
  private drawSmallStars() {
    let live = false;
    for (const entry of this.smallStars) {
      if (!entry.visible || (!entry.live && entry.drawn)) continue;
      live ||= entry.live;
      const renderer = this.smallRenderer;
      if (!renderer) continue;
      const ratio = Math.min(window.devicePixelRatio, 2);
      const size = Math.round(entry.canvas.clientWidth * ratio);
      if (!size) continue;
      // Both sides: a new canvas is 300 by 150, so the width alone can match.
      if (entry.canvas.width !== size || entry.canvas.height !== size) {
        entry.canvas.width = entry.canvas.height = size;
      }
      this.renderSmall(renderer, size);
      entry.context.clearRect(0, 0, size, size);
      entry.context.drawImage(renderer.domElement, 0, 0);
      entry.drawn = true;
    }
    return live;
  }

  private renderSmall(renderer: WebGLRenderer, size: number) {
    renderer.setSize(size, size, false);
    this.smallCamera.position.set(0, 0, ROOM / Math.tan((FIELD_OF_VIEW * Math.PI) / 360));
    this.star.group.position.set(0, 0, 0);
    this.star.setOpacity(1);
    this.star.scene.environment = this.smallReflections;
    renderer.render(this.star.scene, this.smallCamera);
  }

  private createSmallRenderer() {
    const renderer = new WebGLRenderer({ antialias: true, alpha: true });
    this.smallReflections = this.star.light(renderer);
    return renderer;
  }
}

const POSITION = new Vector3();
