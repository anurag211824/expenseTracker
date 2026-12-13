// main.js — students will add JavaScript here as features are built

// Terms page: show the "Last updated" date in Indian format (d/m/yyyy)
(function () {
    const updated = document.getElementById('terms-updated');
    if (!updated) return;

    updated.textContent = new Date().toLocaleDateString('en-IN');
})();
