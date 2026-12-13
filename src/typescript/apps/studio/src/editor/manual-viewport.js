import { sendJson } from "../api.ts";

// A canvas holding the renderer's ID pass allows picking without sending geometry.
async function picker(frame) {
  if (!frame.mask) return null;
  const mask = new Image();
  mask.src = frame.mask;
  await mask.decode();
  const canvas = document.createElement("canvas");
  canvas.width = mask.width;
  canvas.height = mask.height;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(mask, 0, 0);
  return (event) => {
    const rect = event.target.getBoundingClientRect();
    const scale = Math.min(rect.width / mask.width, rect.height / mask.height);
    const x = (event.clientX - rect.x - rect.width / 2) / scale + mask.width / 2;
    const y = (event.clientY - rect.y - rect.height / 2) / scale + mask.height / 2;
    const [r, g, b] = ctx.getImageData(x, y, 1, 1).data;
    return frame.lookup[r + 256 * g + 65536 * b - 1];
  };
}

export class ManualViewport {
  constructor() {
    this.cache = new Map();
    this.reset();
    this.xray = this.isolate = false;
  }
  reset() {
    this.yaw = this.pitch = this.dx = this.dy = 0;
    this.zoom = 1;
  }
  stop() {
    this.controller?.abort();
    this.observer?.disconnect();
  }
  async show(host, data, view, tiles, pick, error) {
    this.stop();
    const controller = (this.controller = new AbortController());
    const signal = controller.signal;
    const camera = { yaw: this.yaw, pitch: this.pitch };
    const request = async (views, width, height) => {
      const body = { ...data, ...camera, width, height, views };
      const key = JSON.stringify(body);
      if (this.cache.has(key)) return this.cache.get(key);
      const result = await sendJson("/api/previews/manual-editor", body, signal);
      if (signal.aborted) return [];
      this.cache.set(key, result.frames);
      if (this.cache.size > 48) this.cache.delete(this.cache.keys().next().value);
      return result.frames;
    };
    const image = new Image();
    image.alt = "Assembly";
    image.draggable = false;
    const transform = () =>
      (image.style.transform =
        "translate(" + this.dx + "px," + this.dy + "px) scale(" + this.zoom + ")");
    transform();
    const busy = document.createElement("span");
    busy.className = "me-rendering";
    busy.textContent = "Rendering…";
    if (view) {
      if (this.last) image.src = this.last;
      host.append(image, busy);
    } else {
      host.textContent = "Choose New to start a subassembly";
    }
    const queue = [];
    let running = false;
    const flush = async () => {
      if (running) return;
      running = true;
      while (queue.length && !signal.aborted) {
        const batch = queue.splice(0, 12).filter((node) => tiles.has(node) && node.isConnected);
        if (!batch.length) continue;
        try {
          const frames = await request(
            batch.map((el) => tiles.get(el)),
            160,
            160,
          );
          frames.forEach((f, i) => (batch[i].src = f.image));
        } catch (e) {
          if (!signal.aborted) error(e);
        }
      }
      running = false;
    };
    this.observer = new IntersectionObserver((entries) => {
      if (signal.aborted) return;
      for (const entry of entries)
        if (entry.isIntersecting) {
          this.observer.unobserve(entry.target);
          queue.push(entry.target);
        }
      flush();
    });
    for (const img of tiles.keys()) this.observer.observe(img);
    if (!view) return;
    try {
      // Skip transient wizard pages before scheduling work on a render worker.
      await new Promise((resolve) => setTimeout(resolve, 85));
      if (signal.aborted) return;
      const [frame] = await request([view], 900, 600);
      if (signal.aborted) return;
      this.last = image.src = frame.image;
      const hit = await picker(frame);
      busy.remove();
      let drag;
      image.onpointerdown = (e) => {
        drag = [e.clientX, e.clientY, this.dx, this.dy];
        image.setPointerCapture(e.pointerId);
      };
      image.onpointermove = (e) => {
        if (!drag) return;
        this.dx = drag[2] + e.clientX - drag[0];
        this.dy = drag[3] + e.clientY - drag[1];
        transform();
      };
      image.onpointerup = (e) => {
        if (drag && Math.hypot(e.clientX - drag[0], e.clientY - drag[1]) < 4) {
          const id = hit?.(e);
          if (id) pick(...id);
        }
        drag = null;
      };
      image.onwheel = (e) => {
        e.preventDefault();
        this.zoom = Math.min(6, Math.max(0.5, this.zoom * Math.exp(-e.deltaY * 0.002)));
        transform();
      };
    } catch (e) {
      if (!signal.aborted) {
        busy.textContent = "Preview unavailable";
        error(e);
      }
    }
  }
}
