// Slide deck keyboard navigation + counter
// Arrow keys / PgUp / PgDn / Space / F (fullscreen) / P (print)

(function () {
  const deck = document.querySelector(".deck");
  const slides = Array.from(document.querySelectorAll(".slide"));
  const counter = document.querySelector(".slide-counter");
  if (!deck || slides.length === 0) return;

  function currentIndex() {
    const top = deck.scrollTop;
    const h = slides[0].getBoundingClientRect().height + 48;
    return Math.round(top / h);
  }

  function goTo(i) {
    const idx = Math.max(0, Math.min(slides.length - 1, i));
    slides[idx].scrollIntoView({ behavior: "smooth", block: "start" });
    updateCounter(idx);
  }

  function updateCounter(idx) {
    if (counter) counter.textContent = `${idx + 1} / ${slides.length}`;
  }

  deck.addEventListener("scroll", () => {
    updateCounter(currentIndex());
  });

  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;
    const i = currentIndex();
    switch (e.key) {
      case "ArrowRight":
      case "ArrowDown":
      case "PageDown":
      case " ":
        e.preventDefault();
        goTo(i + 1);
        break;
      case "ArrowLeft":
      case "ArrowUp":
      case "PageUp":
        e.preventDefault();
        goTo(i - 1);
        break;
      case "Home":
        e.preventDefault();
        goTo(0);
        break;
      case "End":
        e.preventDefault();
        goTo(slides.length - 1);
        break;
      case "f":
      case "F":
        if (!document.fullscreenElement) document.documentElement.requestFullscreen();
        else document.exitFullscreen();
        break;
      case "p":
      case "P":
        window.print();
        break;
    }
  });

  updateCounter(0);
})();
