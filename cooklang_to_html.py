#!/usr/bin/env python3
"""
CookLang to HTML Recipe Converter
Converts .cook files to HTML pages for Cristian's website
"""

import html as html_lib
import json
import re
import sys
from pathlib import Path

SITE_URL = "https://cristianvill.github.io"

# Variants: several versions of one recipe on the same page, with buttons to switch.
# This is an extension of CookLang for this site, not part of the CookLang spec.
#
#   ## Variants
#   - funghi: Risotto ai funghi | Mushroom risotto
#   - pomodoro: Risotto al pomodoro e funghi | Tomato and mushroom risotto
#
# The first variant is the default. Any line in Ingredients, Tools, Instructions, Tips
# or Portioning Guide can start with a tag naming the variants it belongs to:
#
#   - [pomodoro] @crushed tomatoes{200%g}
#   [funghi] Stir in butter, then the cheese.
#   [pomodoro] Stir in butter, then the cheese and torn basil.
#
# Untagged lines belong to every variant. To change a step in one variant, tag the
# old version with the other variants and add the new version with its own tag.
#
# Options: independent choices that work with any variant, each with its own buttons.
#
#   ## Options: Wine
#   - white: White wine
#   - red: Red wine
#
#   - [white] @white wine{1/4%cup}
#   - [red] @red wine{1/4%cup}
#
# The first choice in each group is the default. Tags from the same group mean "any
# of these"; tags from different groups must all match, so [pomodoro, red] shows only
# in the tomato version made with red wine. Every id must be unique across groups.
VARIANT_TAG = re.compile(r'^\[([^\]]+)\]\s*')
OPTIONS_HEADER = 'Options:'


def split_variant_tag(text):
    """'[a, b] rest' -> (('a', 'b'), 'rest'); untagged text -> (None, text)."""
    match = VARIANT_TAG.match(text)
    if not match:
        return None, text
    tags = tuple(t.strip() for t in match.group(1).split(',') if t.strip())
    return tags, text[match.end():]


def parse_cooklang(content):
    """Parse a CookLang file and extract metadata, ingredients, tools, and steps.

    Ingredients, steps, tips and portioning lines are (text, tags) pairs and tools are
    (name, note, tags), where tags is a tuple of variant ids, or None for all variants.
    """
    lines = content.split('\n')

    metadata = {}
    ingredients = []
    tools = []
    steps = []
    current_section = None
    intro = ""
    tips = []
    portioning_guide = []
    # Each group: {'name', 'main', 'choices': [{'id', 'title', 'english'}]}. The
    # Variants group (main) also sets the page heading; Options groups don't.
    groups = []

    for line in lines:
        # Parse metadata
        if line.startswith('>>'):
            key, value = line[2:].split(':', 1)
            metadata[key.strip()] = value.strip()
            continue
        
        # Parse title
        if line.startswith('# '):
            metadata['title'] = line[2:].strip()
            continue
        
        # Section headers
        if line.startswith('## '):
            current_section = line[3:].strip()
            if current_section == 'Variants':
                groups.append({'name': 'Version', 'main': True, 'choices': []})
            elif current_section.startswith(OPTIONS_HEADER):
                name = current_section[len(OPTIONS_HEADER):].strip() or 'Option'
                groups.append({'name': name, 'main': False, 'choices': []})
            continue
        
        # Empty lines
        if not line.strip():
            continue
        
        # Handle each section
        if current_section == "Variants" or (current_section or '').startswith(OPTIONS_HEADER):
            # - id: Name | English name (the English part is for Variants only)
            entry = line.lstrip('- ').strip()
            if ':' not in entry:
                raise ValueError(f"Variant or option line needs 'id: name', got: {line.strip()}")
            choice_id, names = (part.strip() for part in entry.split(':', 1))
            title, _, english = (part.strip() for part in names.partition('|'))
            groups[-1]['choices'].append({'id': choice_id, 'title': title, 'english': english})

        elif current_section == "Portioning Guide":
            portioning_guide.append(split_variant_tag(line.strip())[::-1])

        elif current_section == "Ingredients":
            # Remove the leading dash and parse ingredient
            tags, line = split_variant_tag(line.lstrip('- ').strip())
            # Remove CookLang markup but keep the info
            clean_line = re.sub(r'@([^{]+)\{([^}]*)\}(?:\{([^}]*)\})?', lambda m: format_ingredient(m), line)
            if clean_line:
                ingredients.append((clean_line, tags))

        elif current_section == "Tools":
            # Remove the leading dash and extract tool name
            tags, line = split_variant_tag(line.lstrip('- ').strip())
            # #name{} or #name{}{note}, e.g. #pot{}{for the broth}
            tool_match = re.search(r'#([^{]+)\{[^}]*\}(?:\{([^}]*)\})?', line)
            if tool_match:
                tools.append((tool_match.group(1).strip(), (tool_match.group(2) or '').strip(), tags))

        elif current_section == "Instructions":
            tags, clean_line = split_variant_tag(line.strip())
            if clean_line:
                steps.append((clean_line, tags))

        elif current_section == "Tips":
            tags, tip = split_variant_tag(line.lstrip('- ').strip())
            tips.append((tip, tags))
        
        elif current_section is None and not line.startswith('>>'):
            # Intro text
            intro += line.strip() + " "
    
    # Ids must be unique across groups, since a tag doesn't say which group it means.
    all_ids = [c['id'] for g in groups for c in g['choices']]
    duplicates = sorted({i for i in all_ids if all_ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"Variant/option ids used more than once: {duplicates}")
    empty = [g['name'] for g in groups if not g['choices']]
    if empty:
        raise ValueError(f"Variant/option groups with no choices: {empty}")

    # Every tag must name a declared choice, so a typo can't silently hide a line.
    known = set(all_ids)
    used = [item[-1] for section in (portioning_guide, ingredients, tools, steps, tips)
            for item in section if item[-1]]
    for tags in used:
        unknown = [t for t in tags if t not in known]
        if unknown:
            declared = ', '.join(sorted(known)) or 'none (add a ## Variants or ## Options section)'
            raise ValueError(f"Unknown variant/option tag(s) {unknown}; declared: {declared}")

    main = next((g for g in groups if g['main']), None)
    return {
        'metadata': metadata,
        'intro': intro.strip(),
        'portioning_guide': portioning_guide,
        'ingredients': ingredients,
        'tools': tools,
        'steps': steps,
        'tips': tips,
        'groups': groups,
        'variants': main['choices'] if main else [],
    }

def format_ingredient(match):
    """Format an ingredient from CookLang syntax to readable text."""
    name = match.group(1).strip()
    quantity_unit = match.group(2) if match.group(2) else ""
    notes = match.group(3) if match.lastindex >= 3 and match.group(3) else ""
    
    # Parse quantity and unit
    if '%' in quantity_unit:
        parts = quantity_unit.split('%')
        quantity = parts[0] if parts[0] else ""
        unit = parts[1] if len(parts) > 1 else ""
        result = f"{quantity} {unit} {name}".strip()
    elif quantity_unit:
        result = f"{quantity_unit} {name}".strip()
    else:
        result = name
    
    if notes:
        result += f", {notes}"
    
    return result

# Small drawing shown next to each piece of equipment, from the icon library in
# images/tools.svg. Keys are tool names as written in .cook files; values are symbol
# ids in that file. A tool matches a key when its name is the key or ends with it
# ("small pot" matches "pot"); the longest match wins, so "sheet pan" beats "pan".
# Anything unmatched gets an empty slot (no drawing) so the names still line up.
# To add a tool, draw a new symbol in images/tools.svg and add its names here.
TOOL_ICON_FILE = 'images/tools.svg'
TOOL_ICONS = {
    'pan': 'pan', 'skillet': 'pan', 'frying pan': 'pan', 'saute pan': 'pan',
    'pot': 'pot', 'saucepan': 'pot', 'stockpot': 'pot', 'dutch oven': 'pot',
    'lid': 'lid',
    'spoon': 'spoon', 'wooden spoon': 'spoon',
    'ladle': 'ladle',
    'spatula': 'spatula', 'turner': 'spatula',
    'whisk': 'whisk',
    'tongs': 'tongs',
    'knife': 'knife',
    'cutting board': 'cutting-board', 'board': 'cutting-board',
    'bowl': 'bowl',
    'strainer': 'strainer', 'sieve': 'strainer', 'colander': 'strainer',
    'potato ricer': 'potato-ricer', 'ricer': 'potato-ricer',
    'grater': 'grater', 'box grater': 'grater', 'microplane': 'grater',
    'food processor': 'food-processor',
    'blender': 'blender',
    'measuring cup': 'measuring-cup',
    'scale': 'scale',
    'timer': 'timer',
    'rolling pin': 'rolling-pin',
    'sheet pan': 'sheet-pan', 'baking sheet': 'sheet-pan',
    'oven': 'oven',
}
def tool_icon(name):
    """Symbol id for a tool name, or None if there is no drawing for it yet."""
    key = name.lower()
    matches = [k for k in TOOL_ICONS if key == k or key.endswith(' ' + k)]
    return TOOL_ICONS[max(matches, key=len)] if matches else None


def tool_icon_html(name):
    icon = tool_icon(name)
    if icon is None:
        return '<span class="tool-icon" aria-hidden="true"></span>'
    return (f'<svg class="tool-icon" aria-hidden="true" focusable="false">'
            f'<use href="{TOOL_ICON_FILE}#{icon}"></use></svg>')


def esc(text):
    """Escape text for HTML element content and attributes."""
    return html_lib.escape(text, quote=True)


def generate_html(recipe_data, slug):
    """Generate a recipe page from parsed recipe data. Styles live in styles.css."""
    meta = recipe_data['metadata']
    title = meta.get('title', 'Recipe')
    # Dishes are named in their original language, with the English name for clarity.
    # `>> english:` gives the English name; `>> lang:` is the title's language code (e.g. it, es).
    english = meta.get('english', '')
    title_lang = meta.get('lang', '')
    full_title = f"{title} ({english.lower()})" if english else title
    lang_attr = f' lang="{esc(title_lang)}"' if title_lang else ''
    author = meta.get('source', 'Cristian Villatoro')
    servings = meta.get('servings', '')
    total_time = meta.get('time', '')
    prep_time = meta.get('prep_time', '')
    cook_time = meta.get('cook_time', '')
    intro = recipe_data['intro']
    url = f"{SITE_URL}/{slug}.html"
    groups = recipe_data['groups']
    variants = recipe_data['variants']
    choice_names = {c['id']: c['title'] for g in groups for c in g['choices']}

    # Search engines get the default combination: the first choice in every group.
    # A line is in it if, for each group its tags mention, that group's default is tagged.
    def in_default(tags):
        if not tags:
            return True
        for g in groups:
            ids = {c['id'] for c in g['choices']}
            if ids & set(tags) and g['choices'][0]['id'] not in tags:
                return False
        return True

    structured = {
        "@context": "https://schema.org",
        "@type": "Recipe",
        "name": title,
        "description": intro,
        "author": {"@type": "Person", "name": author},
        "recipeIngredient": [text for text, tags in recipe_data['ingredients'] if in_default(tags)],
        "recipeInstructions": [{"@type": "HowToStep", "text": text}
                               for text, tags in recipe_data['steps'] if in_default(tags)],
        "tool": [{"@type": "HowToTool", "name": name}
                 for name, _, tags in recipe_data['tools'] if in_default(tags)],
    }
    if english:
        structured["alternateName"] = english
    if servings:
        structured["recipeYield"] = f"{servings} servings"
    json_ld = json.dumps(structured, ensure_ascii=False, indent=4).replace('</', '<\\/')

    stats = [("Prep Time", prep_time), ("Cook Time", cook_time),
             ("Total Time", total_time), ("Servings", servings)]
    stats_html = ''.join(
        f'''                    <div class="stat">
                        <span class="stat-label">{label}</span>
                        <span class="stat-value">{esc(value)}</span>
                    </div>
''' for label, value in stats if value)

    def variant_attr(tags):
        """data-variants attribute that the switcher script uses to show and hide items."""
        return f' data-variants="{esc(" ".join(tags))}"' if tags else ''

    def variant_label(tags):
        """Which variants a line belongs to. Visible only if the switcher script doesn't run."""
        if not tags:
            return ''
        names = ', '.join(choice_names[t] for t in tags)
        return f' <span class="variant-label">({esc(names)})</span>'

    def list_items(items, indent=20):
        pad = ' ' * indent
        return ''.join(f'{pad}<li{variant_attr(tags)}>{esc(text)}{variant_label(tags)}</li>\n'
                       for text, tags in items)

    tools_html = ''.join(
        f'                        <li{variant_attr(tags)}>{tool_icon_html(name)}'
        f'<span>{esc(name)}{", " + esc(note) if note else ""}{variant_label(tags)}</span></li>\n'
        for name, note, tags in recipe_data['tools'])

    if variants:
        # One heading per variant; the script shows the selected one.
        heading_html = ''.join(
            f'                <div class="variant-heading" data-variants="{esc(v["id"])}">\n'
            f'                    <h1{lang_attr}>{esc(v["title"])}</h1>\n'
            + (f'                    <p class="recipe-english">{esc(v["english"])}</p>\n' if v['english'] else '')
            + '                </div>\n'
            for v in variants)
    else:
        heading_html = (f'                <h1{lang_attr}>{esc(title)}</h1>\n'
                        + (f'                <p class="recipe-english">{esc(english)}</p>\n' if english else ''))

    # One row of buttons per group: versions first, then options like the wine.
    # Hidden until the script runs, since the buttons do nothing without it.
    for g in sorted(groups, key=lambda g: not g['main']):
        aria = 'Versions of this recipe' if g['main'] else g['name']
        label = ('' if g['main'] else
                 f'                    <span class="variant-group-label">{esc(g["name"])}</span>\n')
        buttons = ''.join(
            f'                    <button type="button" class="variant-btn" data-variant="{esc(c["id"])}" '
            f'aria-pressed="{"true" if i == 0 else "false"}">{esc(c["title"])}</button>\n'
            for i, c in enumerate(g['choices']))
        heading_html += (f'                <div class="variant-switcher" role="group" '
                         f'aria-label="{esc(aria)}" data-group="{esc(g["name"])}" hidden>\n'
                         + label + buttons + '                </div>\n')

    variant_script = ('    <script src="recipe-variants.js" defer></script>\n' if groups else '')

    out = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <!-- Generated by cooklang_to_html.py from {esc(slug)}.cook. Edit the .cook file, not this page. -->
    <title>{esc(full_title)} - Cristian Villatoro</title>
    <meta name="description" content="{esc(intro)}">
    <link rel="canonical" href="{url}">
    <meta property="og:type" content="article">
    <meta property="og:title" content="{esc(full_title)}">
    <meta property="og:description" content="{esc(intro)}">
    <meta property="og:url" content="{url}">
    <meta name="twitter:card" content="summary">
    <link rel="icon" href="favicon-cooking.svg" type="image/svg+xml">
    <link rel="stylesheet" href="styles.css">
    <script type="application/ld+json">
{json_ld}
    </script>
{variant_script}</head>
<body class="cooking-page">
    <a href="#main" class="skip-link">Skip to content</a>
    <nav class="navbar cooking-nav" aria-label="Main">
        <div class="nav-container">
            <div class="nav-brand"><a href="index.html">Cristian Villatoro</a></div>
            <ul class="nav-menu">
                <li><a href="cooking.html">← Back to Cooking</a></li>
                <li><a href="index.html" class="research-link">Research</a></li>
            </ul>
        </div>
    </nav>

    <main id="main" class="container">
        <article class="recipe-detail">
            <a href="cooking.html#recipes" class="back-link">← All Recipes</a>

            <div class="recipe-header">
{heading_html}                <p class="recipe-intro">{esc(intro)}</p>

                <div class="recipe-stats">
{stats_html}                </div>
            </div>
'''

    if recipe_data['portioning_guide']:
        out += '''
            <div class="portioning-guide">
                <h3><span aria-hidden="true">🧮</span> Portioning Guide</h3>
'''
        out += ''.join(f'                <p{variant_attr(tags)}>{esc(text)}{variant_label(tags)}</p>\n'
                       for text, tags in recipe_data['portioning_guide'])
        out += '            </div>\n'

    # Ingredients and equipment share one row on wide screens (stacked on phones)
    # so the two lists don't push the instructions far down the page.
    out += f'''
            <div class="recipe-materials">
                <section class="recipe-section recipe-ingredients">
                    <h2>Ingredients</h2>
                    <ul class="ingredients-list">
{list_items(recipe_data['ingredients'], 24)}                    </ul>
                </section>
'''

    if recipe_data['tools']:
        out += f'''
                <section class="recipe-section recipe-equipment">
                    <h2>Equipment</h2>
                    <ul class="ingredients-list">
{tools_html}                    </ul>
                </section>
'''

    out += '            </div>\n'

    out += f'''
            <section class="recipe-section">
                <h2>Instructions</h2>
                <ol class="instructions-list">
{list_items(recipe_data['steps'])}                </ol>
            </section>
'''

    if recipe_data['tips']:
        out += f'''
            <div class="recipe-notes">
                <h3><span aria-hidden="true">✨</span> Tips</h3>
                <ul>
{list_items(recipe_data['tips'])}                </ul>
            </div>
'''

    out += '''        </article>
    </main>

    <footer class="cooking-footer">
        <div class="container">
            <p><a href="cooking.html">← Back to all recipes</a></p>
        </div>
    </footer>
</body>
</html>
'''
    return out


def main():
    if len(sys.argv) < 2:
        print("Usage: python cooklang_to_html.py recipe.cook [more.cook ...]")
        print("Writes recipe.html next to each .cook file.")
        sys.exit(1)

    for arg in sys.argv[1:]:
        input_file = Path(arg)
        if not input_file.exists():
            print(f"Error: File '{input_file}' not found")
            sys.exit(1)

        try:
            recipe_data = parse_cooklang(input_file.read_text(encoding='utf-8'))
        except ValueError as error:
            print(f"Error in {input_file}: {error}")
            sys.exit(1)
        output_file = input_file.with_suffix('.html')
        output_file.write_text(generate_html(recipe_data, input_file.stem), encoding='utf-8', newline='\n')

        print(f"Converted {input_file} -> {output_file}")
        print(f"  Ingredients: {len(recipe_data['ingredients'])}, "
              f"tools: {len(recipe_data['tools'])}, steps: {len(recipe_data['steps'])}")
        for g in recipe_data['groups']:
            print(f"  {g['name']}: {', '.join(c['id'] for c in g['choices'])}")


if __name__ == "__main__":
    main()
