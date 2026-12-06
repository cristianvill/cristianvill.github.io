// Switch between versions of one recipe, and options like red or white wine, on one page.
// cooklang_to_html.py renders one button row per group (.variant-switcher) and tags
// group-specific lines with data-variants="id1 id2"; untagged lines always show.
// A line is shown when, for every group its tags mention, that group's selected
// choice is one of its tags. The choices that differ from the defaults are kept in
// the URL hash (e.g. risotto.html#pomodoro,red) so a link opens that combination.
// Without JavaScript every line stays visible, labelled with its version or option.
(function () {
    const rows = [...document.querySelectorAll('.variant-switcher')];
    if (!rows.length) return;

    const groups = rows.map(row => {
        const buttons = [...row.querySelectorAll('.variant-btn')];
        const ids = buttons.map(btn => btn.dataset.variant);
        return { row, buttons, ids, active: ids[0] };
    });
    const groupOf = new Map(groups.flatMap(g => g.ids.map(id => [id, g])));
    const tagged = [...document.querySelectorAll('[data-variants]')];
    const siteName = document.title.split(' - ').pop();

    function render(updateUrl) {
        tagged.forEach(el => {
            const tags = el.dataset.variants.split(' ');
            el.hidden = groups.some(g => tags.some(t => g.ids.includes(t)) && !tags.includes(g.active));
        });
        groups.forEach(g => g.buttons.forEach(btn => {
            btn.setAttribute('aria-pressed', String(btn.dataset.variant === g.active));
        }));

        const heading = [...document.querySelectorAll('.variant-heading')].find(h => !h.hidden);
        if (heading) {
            const name = heading.querySelector('h1').textContent;
            const english = heading.querySelector('.recipe-english');
            document.title = (english ? `${name} (${english.textContent.toLowerCase()})` : name)
                + ` - ${siteName}`;
        }

        if (updateUrl) {
            // Only choices that differ from the defaults go in the URL.
            const changed = groups.filter(g => g.active !== g.ids[0]).map(g => g.active);
            const hash = changed.length ? `#${changed.join(',')}` : '';
            history.replaceState(null, '', location.pathname + location.search + hash);
        }
    }

    // Apply the choices named in the URL hash; returns false if it names none.
    function applyHash() {
        const ids = location.hash.slice(1).split(',').filter(id => groupOf.has(id));
        if (!ids.length) return false;
        groups.forEach(g => { g.active = g.ids[0]; });
        ids.forEach(id => { groupOf.get(id).active = id; });
        return true;
    }

    groups.forEach(g => g.buttons.forEach(btn => btn.addEventListener('click', () => {
        g.active = btn.dataset.variant;
        render(true);
    })));

    // Ignore hashes that aren't choices, so links like #main keep working.
    window.addEventListener('hashchange', () => {
        if (applyHash()) render(false);
    });

    document.body.classList.add('variants-ready');
    rows.forEach(row => { row.hidden = false; });
    applyHash();
    render(false);
})();
