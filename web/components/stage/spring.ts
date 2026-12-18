/** A critically damped spring. It can be retargeted at any moment and keeps its speed. */
export class Spring {
  velocity = 0;
  constructor(
    public value: number,
    public target = value,
    /** Higher is faster. The value arrives after about 5 / speed seconds. */
    public speed = 7,
  ) {}

  /** The exact solution, so the motion is the same at 60 and 120 frames per second. */
  step(seconds: number) {
    const offset = this.value - this.target;
    const rate = (this.velocity + this.speed * offset) * seconds;
    const decay = Math.exp(-this.speed * seconds);
    this.value = this.target + (offset + rate) * decay;
    this.velocity = (this.velocity - this.speed * rate) * decay;
    return this.value;
  }

  /** Follows a planned movement and remembers its speed. */
  follow(value: number, seconds: number) {
    if (seconds > 0) this.velocity = (value - this.value) / seconds;
    this.value = this.target = value;
  }

  jump(value: number) {
    this.value = this.target = value;
    this.velocity = 0;
  }

  get resting() {
    return Math.abs(this.value - this.target) < 0.0005 && Math.abs(this.velocity) < 0.0005;
  }
}
