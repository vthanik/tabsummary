for (const root of document.querySelectorAll(".ts-parts:not([data-on])")) {
  root.dataset.on = "";
  const NS = "http://www.w3.org/2000/svg";
  const WIDE = ["bands", "shading", "stripes", "boxes", "bars"];
  const figure = root.querySelector(".ts-parts-figure");
  const first = figure.innerHTML;
  const inputs = [...root.querySelectorAll("input")];
  let chosen = inputs.find((i) => i.checked), drawn = "", shown = null, still = true;

  const drawing = (i) => root.querySelector(`template[data-key="${i.value}"]`);
  const has = (one, piece) => {
    const { part, axis, group } = one.dataset, is = piece.dataset;
    if (axis) return is.axis === axis && !is.part.endsWith("grid");
    return group === undefined ? is.part === part : is.group === group;
  };

  // The light lies behind the figure. It follows the shape of each piece.
  const light = (svg, pieces, boxes) => {
    svg.querySelector(".ts-light")?.remove();
    const layer = document.createElementNS(NS, "g");
    layer.setAttribute("class", "ts-light");
    const put = (name, more) => {
      const one = document.createElementNS(NS, name);
      for (const [k, v] of Object.entries(more)) if (v !== null) one.setAttribute(k, v);
      layer.append(one);
    };
    for (const box of boxes) {
      const [x, y, width, height] = box.split(",");
      put("rect", { x, y, width, height, class: "ts-box" });
    }
    for (const piece of pieces) {
      for (const text of piece.querySelectorAll("text")) {
        const { x, y, width, height } = text.getBBox();
        put("rect", { x: x - 3, y: y - 1, width: width + 6, height: height + 2, rx: 3,
                      transform: text.getAttribute("transform") });
      }
      for (const way of piece.querySelectorAll("path")) {
        if (way.closest("defs")) continue;
        const thin = getComputedStyle(way).fill !== "none" ? " ts-area" : "";
        put("path", { d: way.getAttribute("d"), class: "ts-way" + thin,
                      transform: way.getAttribute("transform") });
      }
      for (const sign of piece.querySelectorAll("use")) {
        put("circle", { cx: sign.getAttribute("x"), cy: sign.getAttribute("y"), r: 6.5 });
      }
    }
    svg.prepend(layer);
  };

  // At first the whole figure is seen. It fades around a part as soon as one is meant.
  const show = (input) => {
    if (input === shown) return;
    shown = input;
    // A part that is not shown yet has a drawing of its own, which stays while it is chosen.
    const other = drawing(input) ?? drawing(chosen);
    const want = other?.dataset.key ?? "";
    if (want !== drawn) {
      if (other) figure.replaceChildren(other.content.cloneNode(true));
      else figure.innerHTML = first;
      drawn = want;
    }
    const pieces = [...figure.querySelectorAll("[data-part]")];
    // An area lies behind everything, so nothing fades for it.
    const boxes = input.dataset.boxes?.split(" ") ?? [];
    const own = boxes.length ? [] : pieces.filter((p) => has(input, p));
    const fade = !still && !boxes.length;
    for (const p of pieces) p.classList.toggle("ts-away", fade && !own.includes(p));
    for (const n of figure.querySelectorAll(".ts-name")) {
      const its = n.dataset.key === input.value;
      n.classList.toggle("ts-lit", its);
      n.classList.toggle("ts-away", !still && !its);
      if (its) n.parentNode.append(n);  // over the others
    }
    light(figure.querySelector("svg"), own, boxes);
    for (const s of root.querySelectorAll("section"))
      s.classList.toggle("ts-open", s.dataset.key === input.value);
    for (const i of inputs) i.parentElement.classList.toggle("ts-lit", i === input);
  };

  // A line is thin: what lies up to 6 pixels away is meant too, a line before an area.
  const under = (event) => {
    const name = event.target.closest?.(".ts-name");
    if (name) return inputs.find((i) => i.value === name.dataset.key) ?? null;
    const found = [];
    for (const far of [0, 3, 6]) {
      for (let turn = 0; turn < (far ? 8 : 1); turn++) {
        const a = (turn * Math.PI) / 4;
        const at = [event.clientX + far * Math.cos(a), event.clientY + far * Math.sin(a)];
        for (const hit of root.getRootNode().elementsFromPoint(...at)) {
          const piece = hit.closest("[data-part]");
          if (piece && figure.contains(piece)) found.push(piece);
        }
      }
    }
    const piece = found.find((p) => !WIDE.includes(p.dataset.part)) ?? found[0];
    if (!piece) return null;
    const { part, axis } = piece.dataset;
    const key = part === "axis_labels" && axis ? `${axis}_axis` : part;
    return inputs.find((i) => i.value === key) ?? null;
  };

  const pin = (input) => {
    shown = null;  // always anew: the drawing and what fades depend on the choice
    chosen = input;
    input.checked = true;
    input.focus({ preventScroll: true });  // the arrow keys go on from here
    show(input);
  };
  figure.addEventListener("pointermove", (e) => {
    if (e.pointerType === "mouse") show(under(e) ?? chosen);
  });
  figure.addEventListener("click", (e) => { const i = under(e); if (i) pin(i); });
  figure.addEventListener("pointerleave", () => show(chosen));
  // With the keys, the name in the figure stays in view, clear of the bar.
  const reveal = () =>
    figure.querySelector(".ts-name.ts-lit")?.scrollIntoView({ block: "nearest" });
  for (const input of inputs) {
    input.addEventListener("change", () => {
      pin(input);
      if (input.matches(":focus-visible")) reveal();  // a tap leaves the page where it is
    });
    input.addEventListener("focus", () => {
      if (input.matches(":focus-visible")) reveal();
    });
    input.parentElement.addEventListener("pointerenter", (e) => {
      if (e.pointerType === "mouse") show(input);
    });
    input.parentElement.addEventListener("pointerleave", () => show(chosen));
  }
  for (const button of root.querySelectorAll("button")) {
    button.addEventListener("click", async () => {
      const code = button.parentElement.querySelector("code");
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.textContent = "Copied";
      } catch {  // no right to the clipboard: the text is marked, ready for the keys
        getSelection().selectAllChildren(code);
        button.textContent = "Marked";
      }
      setTimeout(() => (button.textContent = "Copy"), 1500);
    });
  }
  show(chosen);
  still = false;
}
