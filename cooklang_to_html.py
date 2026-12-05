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

def parse_cooklang(content):
    """Parse a CookLang file and extract metadata, ingredients, tools, and steps."""
    lines = content.split('\n')
    
    metadata = {}
    ingredients = []
    tools = []
    steps = []
    current_section = None
    intro = ""
    tips = []
    portioning_guide = []
    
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
            continue
        
        # Empty lines
        if not line.strip():
            continue
        
        # Handle each section
        if current_section == "Portioning Guide":
            portioning_guide.append(line.strip())
        
        elif current_section == "Ingredients":
            # Remove the leading dash and parse ingredient
            line = line.lstrip('- ').strip()
            # Extract from CookLang format
            clean_line = line
            # Remove CookLang markup but keep the info
            clean_line = re.sub(r'@([^{]+)\{([^}]*)\}(?:\{([^}]*)\})?', lambda m: format_ingredient(m), clean_line)
            if clean_line:
                ingredients.append(clean_line)
        
        elif current_section == "Tools":
            # Remove the leading dash and extract tool name
            line = line.lstrip('- ').strip()
            tool_match = re.search(r'#([^{]+)\{\}', line)
            if tool_match:
                tools.append(tool_match.group(1).strip())
        
        elif current_section == "Instructions":
            # Clean instructions of CookLang syntax for display
            clean_line = line.strip()
            if clean_line:
                steps.append(clean_line)
        
        elif current_section == "Tips":
            # Remove leading dash
            tips.append(line.lstrip('- ').strip())
        
        elif current_section is None and not line.startswith('>>'):
            # Intro text
            intro += line.strip() + " "
    
    return {
        'metadata': metadata,
        'intro': intro.strip(),
        'portioning_guide': portioning_guide,
        'ingredients': ingredients,
        'tools': tools,
        'steps': steps,
        'tips': tips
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

def esc(text):
    """Escape text for HTML element content and attributes."""
    return html_lib.escape(text, quote=True)


def generate_html(recipe_data, slug):
    """Generate a recipe page from parsed recipe data. Styles live in styles.css."""
    meta = recipe_data['metadata']
    title = meta.get('title', 'Recipe')
    author = meta.get('source', 'Cristian Villatoro')
    servings = meta.get('servings', '')
    total_time = meta.get('time', '')
    prep_time = meta.get('prep_time', '')
    cook_time = meta.get('cook_time', '')
    intro = recipe_data['intro']
    url = f"{SITE_URL}/{slug}.html"

    structured = {
        "@context": "https://schema.org",
        "@type": "Recipe",
        "name": title,
        "description": intro,
        "author": {"@type": "Person", "name": author},
        "recipeIngredient": recipe_data['ingredients'],
        "recipeInstructions": [{"@type": "HowToStep", "text": s} for s in recipe_data['steps']],
        "tool": [{"@type": "HowToTool", "name": t} for t in recipe_data['tools']],
    }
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

    def list_items(items, indent=20):
        pad = ' ' * indent
        return ''.join(f'{pad}<li>{esc(item)}</li>\n' for item in items)

    out = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <!-- Generated by cooklang_to_html.py from {esc(slug)}.cook. Edit the .cook file, not this page. -->
    <title>{esc(title)} - Cristian Villatoro</title>
    <meta name="description" content="{esc(intro)}">
    <link rel="canonical" href="{url}">
    <meta property="og:type" content="article">
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(intro)}">
    <meta property="og:url" content="{url}">
    <meta name="twitter:card" content="summary">
    <link rel="icon" href="favicon.svg" type="image/svg+xml">
    <link rel="stylesheet" href="styles.css">
    <script type="application/ld+json">
{json_ld}
    </script>
</head>
<body class="cooking-page">
    <a href="#main" class="skip-link">Skip to content</a>
    <nav class="navbar cooking-nav" aria-label="Main">
        <div class="nav-container">
            <div class="nav-brand"><a href="index.html">Cristian Villatoro</a></div>
            <ul class="nav-menu">
                <li><a href="cooking.html">← Back to Cooking</a></li>
            </ul>
        </div>
    </nav>

    <main id="main" class="container">
        <article class="recipe-detail">
            <a href="cooking.html#recipes" class="back-link">← All Recipes</a>

            <div class="recipe-header">
                <h1>{esc(title)}</h1>
                <p class="recipe-intro">{esc(intro)}</p>

                <div class="recipe-stats">
{stats_html}                </div>
            </div>
'''

    if recipe_data['portioning_guide']:
        out += '''
            <div class="portioning-guide">
                <h3><span aria-hidden="true">🧮</span> Portioning Guide</h3>
'''
        out += ''.join(f'                <p>{esc(line)}</p>\n' for line in recipe_data['portioning_guide'])
        out += '            </div>\n'

    out += f'''
            <section class="recipe-section">
                <h2>Ingredients</h2>
                <ul class="ingredients-list">
{list_items(recipe_data['ingredients'])}                </ul>
            </section>
'''

    if recipe_data['tools']:
        out += f'''
            <section class="recipe-section">
                <h2>Equipment</h2>
                <ul class="ingredients-list">
{list_items(recipe_data['tools'])}                </ul>
            </section>
'''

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

        recipe_data = parse_cooklang(input_file.read_text(encoding='utf-8'))
        output_file = input_file.with_suffix('.html')
        output_file.write_text(generate_html(recipe_data, input_file.stem), encoding='utf-8', newline='\n')

        print(f"Converted {input_file} -> {output_file}")
        print(f"  Ingredients: {len(recipe_data['ingredients'])}, "
              f"tools: {len(recipe_data['tools'])}, steps: {len(recipe_data['steps'])}")


if __name__ == "__main__":
    main()
