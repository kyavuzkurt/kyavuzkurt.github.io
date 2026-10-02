console.log(String.raw`
              ___
   __________|o  |>
  |__________|___|
    //      //
    \\      \\
   ""      ""
  Hi! You found the quadruped. No trackers here, just robots.
  github.com/kyavuzkurt
`);

// Easter egg (home page only): click the name in the header four times in a row and the
// footer robot falls from the header down to its spot on the footer line. On other pages
// the name stays a plain link.
(() => {
  const title = document.querySelector(".site-title");
  const footer = document.querySelector("footer");
  if (!title || !footer) return;
  if (location.pathname !== "/" && location.pathname !== title.pathname) return;

  const CLICK_WINDOW_MS = 400;
  const GRAVITY_PX_PER_S2 = 3000;

  let clicks = 0;
  let timer;
  let falling = false;

  title.addEventListener("click", (event) => {
    // Leave new-tab / modified clicks alone.
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    clearTimeout(timer);
    clicks += 1;
    if (clicks >= 4) {
      clicks = 0;
      drop();
      return;
    }
    timer = setTimeout(() => {
      clicks = 0;
    }, CLICK_WINDOW_MS);
  });

  // Once the robot has fallen and landed, it leads somewhere. Until then there is no link,
  // so no pointer cursor and nothing to find by accident.
  function openDoor() {
    if (footer.querySelector(".robot-door")) return;
    const peek = getComputedStyle(footer, "::after");
    const door = document.createElement("a");
    door.className = "robot-door";
    door.href = "/sisyphus/";
    door.setAttribute("aria-label", "Continue");
    Object.assign(door.style, {
      top: `-${peek.height}`,
      right: peek.right,
      width: peek.width,
      height: peek.height,
    });
    footer.append(door);
    footer.classList.add("robot-ready");
  }

  function drop() {
    if (falling) return;
    // No fall animation under reduced motion, but the robot still counts as having fallen.
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      openDoor();
      return;
    }

    // Reuse the footer robot's drawing and placement from the stylesheet.
    const peek = getComputedStyle(footer, "::after");
    const mask = peek.maskImage && peek.maskImage !== "none" ? peek.maskImage : peek.webkitMaskImage;
    if (!mask || mask === "none") return;
    falling = true;

    const width = parseFloat(peek.width);
    const height = parseFloat(peek.height);
    const footerRect = footer.getBoundingClientRect();
    const titleRect = title.getBoundingClientRect();
    const startX = titleRect.left + titleRect.width / 2 - width / 2 + scrollX;
    const startY = titleRect.top + scrollY;
    const endX = footerRect.right - parseFloat(peek.right) - width + scrollX;
    const endY = footerRect.top - height + scrollY;

    // Outer element moves sideways at constant speed; inner one falls and spins.
    const outer = document.createElement("div");
    outer.setAttribute("aria-hidden", "true");
    Object.assign(outer.style, {
      position: "absolute",
      left: "0",
      top: "0",
      pointerEvents: "none",
      zIndex: "10",
    });
    const robot = document.createElement("div");
    Object.assign(robot.style, {
      width: width + "px",
      height: height + "px",
      background: "var(--muted)",
      opacity: peek.opacity,
      maskImage: mask,
      webkitMaskImage: mask,
      maskRepeat: "no-repeat",
      webkitMaskRepeat: "no-repeat",
      maskSize: "contain",
      webkitMaskSize: "contain",
    });
    outer.append(robot);
    document.body.append(outer);
    footer.classList.add("robot-away");

    const duration = Math.max(450, Math.sqrt((2 * (endY - startY)) / GRAVITY_PX_PER_S2) * 1000);
    outer.animate(
      [{ transform: `translateX(${startX}px)` }, { transform: `translateX(${endX}px)` }],
      { duration, easing: "linear", fill: "forwards" },
    );
    robot.animate(
      [
        { transform: `translateY(${startY}px) rotate(0turn)` },
        { transform: `translateY(${endY}px) rotate(1turn)` },
      ],
      // Ease-in quad: speeds up like a falling object.
      { duration, easing: "cubic-bezier(0.55, 0.085, 0.68, 0.53)", fill: "forwards" },
    ).onfinish = () => {
      robot.animate(
        [
          { transform: `translateY(${endY}px)` },
          { transform: `translateY(${endY - 10}px)` },
          { transform: `translateY(${endY}px)` },
        ],
        { duration: 260, easing: "ease-out", fill: "forwards" },
      ).onfinish = () => {
        footer.classList.remove("robot-away");
        outer.remove();
        falling = false;
        openDoor();
      };
    };
  }
})();

// The footer robot ducks behind the footer line when the cursor gets close (see footer.robot-duck).
(() => {
  const footer = document.querySelector("footer");
  if (!footer) return;

  const NEAR_PX = 80;
  let x = null;
  let y = null;
  let pending = false;

  function update() {
    pending = false;
    if (x === null) return;
    const peek = getComputedStyle(footer, "::after");
    if (peek.content === "none") return;
    const rect = footer.getBoundingClientRect();
    const right = rect.right - parseFloat(peek.right);
    const left = right - parseFloat(peek.width);
    const bottom = rect.top;
    const top = bottom - parseFloat(peek.height);
    const dx = Math.max(left - x, 0, x - right);
    const dy = Math.max(top - y, 0, y - bottom);
    // Once it leads somewhere (robot-ready), it stops hiding from the cursor.
    const near = Math.hypot(dx, dy) < NEAR_PX && !footer.classList.contains("robot-ready");
    footer.classList.toggle("robot-duck", near);
  }

  function schedule() {
    if (!pending) {
      pending = true;
      requestAnimationFrame(update);
    }
  }

  document.addEventListener("pointermove", (event) => {
    if (event.pointerType === "touch") return;
    x = event.clientX;
    y = event.clientY;
    schedule();
  }, { passive: true });
  // The robot moves under a still cursor while scrolling.
  addEventListener("scroll", schedule, { passive: true });
  // Cursor left the window: peek back up.
  document.addEventListener("mouseout", (event) => {
    if (!event.relatedTarget) {
      x = y = null;
      footer.classList.remove("robot-duck");
    }
  });
})();
