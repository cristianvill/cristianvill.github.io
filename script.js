// Smooth scrolling for in-page links is handled in CSS (html { scroll-behavior: smooth })
// so the URL hash still updates and links work without JavaScript.

// Recipe filtering: build one button per category actually used by a recipe card,
// so the page never offers a filter that shows nothing.
const filterBar = document.querySelector('.recipe-filters');
const recipeCards = document.querySelectorAll('.recipe-card');

if (filterBar && recipeCards.length) {
    const categories = [...new Set(
        [...recipeCards].map(card => card.dataset.category).filter(Boolean)
    )];

    if (categories.length < 2) {
        // Filtering a single category is pointless; hide the bar.
        filterBar.hidden = true;
    } else {
        const makeButton = (value, label) => {
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'filter-btn';
            button.dataset.filter = value;
            button.textContent = label;
            button.setAttribute('aria-pressed', 'false');
            filterBar.appendChild(button);
            return button;
        };

        const buttons = [
            makeButton('all', 'All'),
            ...categories.map(c => makeButton(c, c.charAt(0).toUpperCase() + c.slice(1))),
        ];

        const applyFilter = value => {
            buttons.forEach(btn => {
                const active = btn.dataset.filter === value;
                btn.classList.toggle('active', active);
                btn.setAttribute('aria-pressed', String(active));
            });
            recipeCards.forEach(card => {
                card.hidden = value !== 'all' && card.dataset.category !== value;
            });
        };

        buttons.forEach(btn => btn.addEventListener('click', () => applyFilter(btn.dataset.filter)));
        applyFilter('all');
    }
}

// Slightly stronger navbar shadow once the page is scrolled
const navbar = document.querySelector('.navbar');
if (navbar) {
    const updateNavbar = () => navbar.classList.toggle('scrolled', window.scrollY > 50);
    window.addEventListener('scroll', updateNavbar, { passive: true });
    updateNavbar();
}
