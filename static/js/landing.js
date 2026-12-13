// Landing page: "How it works" video modal
(function () {
    const trigger = document.getElementById('video-modal-trigger');
    const modal = document.getElementById('video-modal');
    if (!trigger || !modal) return;

    const closeButton = modal.querySelector('.video-modal-close');
    let frame = modal.querySelector('.video-modal-frame');

    function isOpen() {
        return modal.classList.contains('video-modal-is-open');
    }

    function openModal() {
        frame.src = trigger.dataset.videoUrl;
        modal.classList.add('video-modal-is-open');
        document.body.classList.add('video-modal-open');
        closeButton.focus();
    }

    function closeModal() {
        frame.src = ''; // unloads the player, so no audio keeps playing

        // Swap in a fresh iframe, otherwise every open and close adds an
        // entry to the browser history and the Back button gets stuck on them
        const freshFrame = frame.cloneNode();
        frame.replaceWith(freshFrame);
        frame = freshFrame;
        modal.classList.remove('video-modal-is-open');
        document.body.classList.remove('video-modal-open');
        trigger.focus();
    }

    trigger.addEventListener('click', openModal);
    closeButton.addEventListener('click', closeModal);

    // Only clicks on the dark area itself, not on the video box
    modal.addEventListener('click', function (event) {
        if (event.target === modal) closeModal();
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && isOpen()) closeModal();
    });

    // Keep keyboard focus from moving to the page behind the modal
    document.addEventListener('focusin', function (event) {
        if (isOpen() && !modal.contains(event.target)) closeButton.focus();
    });
})();
