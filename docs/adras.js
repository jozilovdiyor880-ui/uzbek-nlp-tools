{
  // Adras: every thread is dyed before weaving, so the edges of the pattern are
  // feathered. Each thread is drawn on its own, shifted a little up or down.
  const cloth = document.getElementById("cloth");
  const LAYERS = [["#f6bd2c", 1], ["#1d1420", 0.86], ["#fff6ea", 0.72], ["#0b7f84", 0.6], ["#fff6ea", 0.4], ["#d3164a", 0.3], ["#f6bd2c", 0.1]];
  const draw = () => {
    const { clientWidth: width, clientHeight: height } = cloth;
    const scale = Math.min(devicePixelRatio || 1, 2);
    cloth.width = width * scale;
    cloth.height = height * scale;
    const pen = cloth.getContext("2d");
    pen.scale(scale, scale);
    let seed = 7;
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const tile = Math.max(150, Math.min(230, width / 2.4)), tall = tile * 1.5, thread = 2.5;
    pen.fillStyle = "#8f0d30";
    pen.fillRect(0, 0, width, height);
    for (let x = 0; x < width; x += thread) {
      const column = Math.floor(x / tile);
      const across = Math.abs((x / tile - column) * 2 - 1); // 0 in the middle of a motif, 1 at its edge
      const shift = (random() - 0.5) * 16 + (Math.floor(x / 10) % 2) * 7;
      for (let y = (column % 2 ? 0 : -tall / 2); y < height + tall; y += tall) {
        for (const [color, size] of LAYERS) {
          if (across >= size) continue;
          const half = (tall / 2) * size * (1 - (across / size) ** 1.5) * 0.96;
          pen.fillStyle = color;
          pen.fillRect(x, y - half + shift + random() * 5, thread, half * 2 - random() * 5);
        }
      }
      pen.fillStyle = x % 5 ? "#0000000d" : "#ffffff14";
      pen.fillRect(x, 0, 1, height);
    }
  };
  const resized = new ResizeObserver(draw);
  resized.observe(cloth);
}
