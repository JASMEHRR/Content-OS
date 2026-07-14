// Approval queue keyboard flow: J/K move, A approve, R reject, Space play/pause.
// Autoplays the focused card's preview, pauses the rest.
(function () {
  const cards = Array.from(document.querySelectorAll("#approval-list .approval-card"));
  if (!cards.length) return;
  let index = 0;

  function focusCard(i) {
    index = Math.max(0, Math.min(cards.length - 1, i));
    cards.forEach((card, n) => {
      card.classList.toggle("focused", n === index);
      const video = card.querySelector("video");
      if (!video) return;
      if (n === index) {
        video.play().catch(() => {});
      } else {
        video.pause();
      }
    });
    cards[index].scrollIntoView({ block: "center", behavior: "smooth" });
  }

  function act(kind) {
    const form = cards[index].querySelector(`form[action$="/${kind}"]`);
    if (form) form.submit();
  }

  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;
    switch (e.key.toLowerCase()) {
      case "j": case "arrowdown": e.preventDefault(); focusCard(index + 1); break;
      case "k": case "arrowup": e.preventDefault(); focusCard(index - 1); break;
      case "a": case "enter": e.preventDefault(); act("approve"); break;
      case "r": e.preventDefault(); act("reject"); break;
      case " ": {
        e.preventDefault();
        const video = cards[index].querySelector("video");
        if (video) video.paused ? video.play().catch(() => {}) : video.pause();
        break;
      }
    }
  });

  focusCard(0);
})();
