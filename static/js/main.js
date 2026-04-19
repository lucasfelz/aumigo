function toggleNav() {
    const nav = document.getElementById('navLinks');
    nav.classList.toggle('open');
}

// Copy PIX key on click
document.addEventListener('DOMContentLoaded', () => {
    const pixKey = document.querySelector('.pix-key');
    if (pixKey) {
        pixKey.addEventListener('click', () => {
            navigator.clipboard.writeText(pixKey.textContent.trim()).then(() => {
                const orig = pixKey.textContent;
                pixKey.textContent = '✓ Copiado!';
                setTimeout(() => { pixKey.textContent = orig; }, 1500);
            });
        });
        pixKey.title = 'Clique para copiar';
    }

    // Scroll reveal
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(e => {
            if (e.isIntersecting) {
                e.target.style.opacity = '1';
                e.target.style.transform = 'translateY(0)';
                observer.unobserve(e.target);
            }
        });
    }, { threshold: 0.1 });

    document.querySelectorAll('.livro-card, .post-card, .step-card, .stat-item, .requisito-card, .valor-card').forEach(el => {
        el.style.opacity = '0';
        el.style.transform = 'translateY(16px)';
        el.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
        observer.observe(el);
    });
});
