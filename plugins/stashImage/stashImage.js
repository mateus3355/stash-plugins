(function () {
  "use strict";

  // Stash has no plugin patch point for the lightbox carousel (only "LightboxLink"),
  // so this watches the DOM for the lightbox and adjusts it once per element.
  // Background: https://github.com/stashapp/stash/issues/2389

  const handled = new WeakSet();
  const stopPropagation = (event) => event.stopPropagation();

  function patchLightbox() {
    // Disable mouseup on lightbox images, so a small click/drag doesn't change the image.
    document.querySelectorAll(".Lightbox-carousel-image img").forEach((img) => {
      img.onmouseup = (e) => (e.stopPropagation(), false);
    });

    // Disable clicks on the carousel outside the image, so they don't close the lightbox.
    const lightbox = document.querySelector(".Lightbox-carousel");
    if (!lightbox) return;
    if (!handled.has(lightbox)) {
      handled.add(lightbox);
      lightbox.addEventListener("click", stopPropagation);
    }

    // Open the footer link in a new tab instead of navigating away from the lightbox.
    const link = document.querySelector(".Lightbox-footer a");
    if (link && !handled.has(link)) {
      handled.add(link);
      link.setAttribute("target", "_blank");
      link.addEventListener("click", stopPropagation);
    }
  }

  patchLightbox();
  new MutationObserver(patchLightbox).observe(document.body, { childList: true, subtree: true });
})();
