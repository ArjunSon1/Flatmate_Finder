// Arrow buttons for the photos on a room card. After the last photo comes the first again.
for (const slider of document.querySelectorAll("[data-slider]")) {
  const strip = slider.querySelector(".slides");
  const count = strip.children.length;
  if (count < 2) continue;

  for (const arrow of slider.querySelectorAll("[data-step]")) {
    arrow.hidden = false;
    arrow.addEventListener("click", () => {
      const shown = Math.round(strip.scrollLeft / strip.clientWidth);
      const wanted = (shown + Number(arrow.dataset.step) + count) % count;
      strip.scrollTo({ left: wanted * strip.clientWidth, behavior: "smooth" });
    });
  }
}
