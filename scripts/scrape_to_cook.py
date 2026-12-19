#!/usr/bin/env python3

################################################################################
#
# scrape_to_cook.py
# ----------------
# Scrape a recipe from a URL and convert it to CookLang format
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 14 Jun 2026
# @version 0.1.0
#
################################################################################

import sys
import re
import os
import argparse
import html as html_lib
import json
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
import urllib.parse
from bs4 import BeautifulSoup
import yaml

try:
    from recipe_scrapers import (
        scrape_html,
        WebsiteNotImplementedError,
    )
    from recipe_scrapers._exceptions import RecipeScrapersExceptions
    RECIPE_SCRAPERS_AVAILABLE = True
except ImportError:
    RECIPE_SCRAPERS_AVAILABLE = False

try:
    from scripts.youtube_recipe import is_youtube_url, extract_youtube_recipe
except ImportError:
    from youtube_recipe import is_youtube_url, extract_youtube_recipe

COMMON_UNITS = {
    "cup", "cups", "tbsp", "tablespoon", "tablespoons", "tsp", "teaspoon", "teaspoons",
    "g", "gram", "grams", "ml", "milliliter", "milliliters", "oz", "ounce", "ounces",
    "lb", "pound", "pounds", "kg", "kilogram", "kilograms", "can", "cans", "clove",
    "cloves", "pinch", "pinches", "slice", "slices", "package", "packages", "bag",
    "bags", "canister", "canisters", "jar", "jars", "head", "heads", "bunch", "bunches",
    "sprig", "sprigs", "piece", "pieces", "large", "medium", "small", "handful", "handfuls",
    "stick", "sticks"
}

UNIT_NORMALIZATION = {
    "tablespoon": "Tbsp",
    "tablespoons": "Tbsp",
    "tbsp": "Tbsp",
    "teaspoon": "tsp",
    "teaspoons": "tsp",
    "ounce": "oz",
    "ounces": "oz",
    "pound": "lb",
    "pounds": "lbs",
}

_COOKLANG_TAG_RE = re.compile(r"@[^{]+\{[^}]*\}|#[^{]+\{[^}]*\}|~\{[^}]*\}")


def clean_html_text(text):
    if not text:
        return ""
    cleaned = html_lib.unescape(str(text))
    cleaned = re.sub(r"</?[a-zA-Z][^>]*>", "", cleaned)
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _split_trailing_notes(text):
    text = re.sub(r"\(\(([^()]+)\)\)", r"(\1)", text).strip()
    notes = []
    while True:
        m = re.search(r"\s*\(([^()]+)\)\s*$", text)
        if not m:
            break
        notes.insert(0, m.group(1).strip())
        text = text[:m.start()].rstrip()
    return text.rstrip(",").strip(), "; ".join(notes)


def _replace_outside_tags(text, pattern, repl, count=0, flags=re.IGNORECASE):
    protected = [m.span() for m in _COOKLANG_TAG_RE.finditer(text)]
    parts = []
    last = 0
    replaced = 0
    for m in re.finditer(pattern, text, flags):
        if count and replaced >= count:
            break
        start, end = m.span()
        if any(start < p_end and end > p_start for p_start, p_end in protected):
            continue
        parts.append(text[last:start])
        parts.append(repl(m) if callable(repl) else repl)
        last = end
        replaced += 1
    parts.append(text[last:])
    return "".join(parts)

COMMON_COOKWARE_KEYWORDS = [
    "bowl", "mixing bowl", "pan", "baking pan", "baking sheet", "saucepan", "pot",
    "skillet", "frying pan", "griddle", "oven", "microwave", "blender", "food processor",
    "stand mixer", "hand mixer", "whisk", "spatula", "wooden spoon", "knife", "cutting board",
    "strainer", "colander", "peeler", "grater", "measuring cup", "measuring spoon",
    "casserole dish", "tart pan", "muffin tin", "loaf pan", "cookie scoop", "wire rack"
]

def parse_iso_duration(duration_str):
    if not duration_str:
        return ""
    m = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', duration_str)
    if not m:
        return duration_str
    hours, minutes, seconds = m.groups()
    parts = []
    if hours:
        h_val = int(hours)
        parts.append(f"{h_val} hour" + ("s" if h_val != 1 else ""))
    if minutes:
        m_val = int(minutes)
        parts.append(f"{m_val} minute" + ("s" if m_val != 1 else ""))
    return " ".join(parts)

def format_minutes_to_duration(minutes):
    if not minutes:
        return ""
    try:
        minutes = int(round(float(minutes)))
    except (ValueError, TypeError):
        return str(minutes)
    if minutes <= 0:
        return ""
    hours = minutes // 60
    rem_minutes = minutes % 60
    parts = []
    if hours:
        parts.append(f"{hours} hour" + ("s" if hours != 1 else ""))
    if rem_minutes:
        parts.append(f"{rem_minutes} minute" + ("s" if rem_minutes != 1 else ""))
    return " ".join(parts)

def parse_fraction(val_str):
    val_str = val_str.strip()
    unicode_fractions = {
        '½': 0.5, '⅓': 0.33, '⅔': 0.67, '¼': 0.25, '¾': 0.75,
        '⅕': 0.2, '⅖': 0.4, '⅗': 0.6, '⅘': 0.8, '⅙': 0.17, '⅚': 0.83,
        '⅛': 0.125, '⅜': 0.375, '⅝': 0.625, '⅞': 0.875
    }
    for char, float_val in unicode_fractions.items():
        if char in val_str:
            val_str = val_str.replace(char, f" {float_val}")
            
    parts = val_str.split()
    total = 0.0
    for part in parts:
        if '/' in part:
            try:
                num, denom = part.split('/')
                total += float(num) / float(denom)
            except ValueError:
                pass
        else:
            try:
                total += float(part)
            except ValueError:
                pass
    if total > 0.0:
        if total.is_integer():
            return str(int(total))
        return f"{total:.2f}".rstrip('0').rstrip('.')
    return val_str

def parse_ingredient(ing_line):
    ignored_ingredients = []
    try:
        config_path = os.path.join("cook", "config", "ignored_ingredients.yaml")
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                ignored_ingredients = yaml.safe_load(f) or []
    except Exception:
        pass
        
    ing_line_clean = clean_html_text(ing_line)
    ing_line_clean = re.sub(r"\(\(([^()]+)\)\)", r"(\1)", ing_line_clean)
    for ignored in ignored_ingredients:
        if ing_line_clean.lower() == ignored.lower():
            return ing_line_clean
            
    m_attached = re.match(r'^(\d+(?:\.\d+)?)(g|ml|kg|oz|lb)\b', ing_line_clean, re.I)
    if m_attached:
        qty = m_attached.group(1)
        unit = m_attached.group(2).lower()
        remaining = ing_line_clean[len(m_attached.group(0)):].strip()
        name = re.sub(r'^(?:of\s+)', '', remaining).strip()
        name, notes = _split_trailing_notes(name)
        for ignored in ignored_ingredients:
            if name.lower() == ignored.lower():
                return ing_line_clean
        notes_part = f" ({notes})" if notes else ""
        return f"@{name}{{{qty}%{unit}}}{notes_part}"

    qty_regex = r'^(\d+\s+\d+/\d+|\d+\s*[½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞]|\d+/\d+|\d+\.\d+|\d+|[½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞])'
    qty_match = re.match(qty_regex, ing_line_clean)
    
    if not qty_match:
        name, notes = _split_trailing_notes(ing_line_clean)
        for ignored in ignored_ingredients:
            if name.lower() == ignored.lower():
                return ing_line_clean
        notes_part = f" ({notes})" if notes else ""
        return f"@{name}{{}}{notes_part}"
        
    qty_raw = qty_match.group(1)
    remaining = ing_line_clean[len(qty_raw):].strip()
    qty = parse_fraction(qty_raw)
    
    words = remaining.split()
    if not words:
        return f"@ingredient{{{qty}}}"
        
    first_word = words[0].lower().rstrip(',')
    unit = ""
    ing_name_words = words
    if first_word in COMMON_UNITS:
        unit = UNIT_NORMALIZATION.get(first_word, first_word)
        ing_name_words = words[1:]
        if ing_name_words and re.match(r'^\(\d+(?:g|oz|ml)\)$', ing_name_words[0], re.I):
            unit = f"{unit} {ing_name_words[0]}"
            ing_name_words = ing_name_words[1:]
        
    if ing_name_words and ing_name_words[0].lower() == "of":
        ing_name_words = ing_name_words[1:]
        
    name, notes = _split_trailing_notes(" ".join(ing_name_words))
    
    for ignored in ignored_ingredients:
        if name.lower() == ignored.lower():
            return ing_line_clean
            
    unit_part = f"%{unit}" if unit else ""
    notes_part = f" ({notes})" if notes else ""
    
    return f"@{name}{{{qty}{unit_part}}}{notes_part}"

def format_time_range(text):
    pattern_range = r'(\d+)\s*(?:-|to)\s*(\d+)\s*(minutes|minute|hours|hour|seconds|second|secs|sec)'
    text = re.sub(
        pattern_range,
        lambda m: f"{m.group(1)} to ~{{{m.group(2)}%{m.group(3)}}}",
        text,
        flags=re.IGNORECASE,
    )

    pattern_single = r'\b(for|about(?:\s+another)?|approx(?:imately)?)\s+(\d+)\s*(minutes?|hours?|seconds?|secs?)\b'
    text = _replace_outside_tags(
        text,
        pattern_single,
        lambda m: f"{m.group(1)} ~{{{m.group(2)}%{m.group(3)}}}",
        flags=re.IGNORECASE,
    )

    return text

def resolve_category(category_name):
    if not category_name:
        return "main"
    category_lower = category_name.lower().strip()
    
    if any(kw in category_lower for kw in ["dessert", "sweet", "cake", "cookie", "bar"]):
        if any(kw in category_lower for kw in ["cookie", "bar"]):
            return "cookies-and-bars"
        return "desserts"
    if any(kw in category_lower for kw in ["bread", "bun", "dough", "roll"]):
        return "breads"
    if any(kw in category_lower for kw in ["breakfast", "brunch", "waffle", "pancake"]):
        return "breakfast"
    if any(kw in category_lower for kw in ["drink", "beverage", "cocktail", "smoothie"]):
        return "beverages"
    if any(kw in category_lower for kw in ["sauce", "dressing", "dip", "salsa", "gravy"]):
        return "sauces-and-dressings"
    if any(kw in category_lower for kw in ["soup", "stew", "chowder", "chili"]):
        return "soups-and-stews"
    if any(kw in category_lower for kw in ["salad", "side", "appetizer", "snack"]):
        return "sides"
    if any(kw in category_lower for kw in ["lunch"]):
        return "lunches"
    if any(kw in category_lower for kw in ["mediterranean"]):
        return "mediterranean"
        
    return "main"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}

_BROWSERLESS_SEMAPHORE = threading.Semaphore(4)


def _is_challenge_page(html):
    """Detect anti-bot interstitial pages that contain no recipe HTML."""
    if not html:
        return True
    lower = html[:8000].lower()
    return (
        "<title>just a moment...</title>" in lower
        or "cf-browser-verification" in lower
        or "enable javascript and cookies to continue" in lower
    )


def _fetch_via_curl(url, output_path=None):
    """Attempt HTTP/2 browser-like fetch via curl when urllib is blocked."""
    curl_bin = shutil.which("curl")
    if not curl_bin:
        return None
    cmd = [curl_bin, "-sL", "--fail", "--max-time", "20"]
    for key, val in BROWSER_HEADERS.items():
        cmd.extend(["-H", f"{key}: {val}"])
    if output_path:
        cmd.extend(["-o", output_path])
    cmd.append(url)
    res = subprocess.run(cmd, capture_output=True, text=not output_path, timeout=25)
    if res.returncode != 0:
        return None
    if output_path:
        return True
    if not _is_challenge_page(res.stdout):
        return res.stdout
    return None


def fetch_via_browserless(url, browserless_url="http://localhost:3000"):
    """Fetch rendered HTML through a local Browserless Chromium instance."""
    with _BROWSERLESS_SEMAPHORE:
        try:
            endpoint = f"{browserless_url.rstrip('/')}/function"
            fn_code = f"""
export default async ({{ page }}) => {{
  await page.setUserAgent("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36");
  await page.setExtraHTTPHeaders({{
    "Accept-Language": "en-US,en;q=0.9",
    "sec-ch-ua": "\\"Chromium\\";v=\\"128\\", \\"Not;A=Brand\\";v=\\"24\\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\\"Linux\\""
  }});
  await page.goto({json.dumps(url)}, {{ waitUntil: "networkidle2", timeout: 30000 }});
  return await page.content();
}};
"""
            req = urllib.request.Request(
                endpoint,
                data=fn_code.encode("utf-8"),
                headers={"Content-Type": "application/javascript"},
            )
            with urllib.request.urlopen(req, timeout=35) as response:
                return response.read().decode("utf-8")
        except Exception as e:
            print(f"Browserless fetch failed: {e}", file=sys.stderr)
            return None


def fetch_html(url, timeout=15):
    """Fetch HTML from a local file or URL, falling back to curl and Browserless on 403/challenges."""
    if url.startswith("file://"):
        path = urllib.request.url2pathname(url[7:])
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    elif os.path.exists(url):
        with open(url, "r", encoding="utf-8") as f:
            return f.read()

    browserless_env = os.environ.get("BROWSERLESS_URL", "http://localhost:3000")
    is_protected_site = any(
        domain in url for domain in ["allrecipes.com", "nytimes.com", "cooking.nytimes.com"]
    )

    if is_protected_site and browserless_env:
        html = fetch_via_browserless(url, browserless_env)
        if html and not _is_challenge_page(html):
            return html

    last_error = None
    req = urllib.request.Request(url, headers=BROWSER_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            html = response.read().decode("utf-8", errors="replace")
            if not _is_challenge_page(html):
                return html
            last_error = RuntimeError("HTTP challenge page returned")
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403, 429):
            raise
        last_error = e

    curl_html = _fetch_via_curl(url)
    if curl_html:
        return curl_html

    if browserless_env:
        print(
            f"Fetch blocked for {url}. Attempting fetch via Browserless...",
            file=sys.stderr,
        )
        html = fetch_via_browserless(url, browserless_env)
        if html and not _is_challenge_page(html):
            return html

    raise last_error

def find_recipe_in_json(data):
    if isinstance(data, dict):
        type_val = data.get("@type")
        if type_val == "Recipe" or (isinstance(type_val, list) and "Recipe" in type_val):
            return data
        for k, v in data.items():
            if k == "@graph" and isinstance(v, list):
                for item in v:
                    recipe = find_recipe_in_json(item)
                    if recipe:
                        return recipe
            elif isinstance(v, (dict, list)):
                recipe = find_recipe_in_json(v)
                if recipe:
                    return recipe
    elif isinstance(data, list):
        for item in data:
            recipe = find_recipe_in_json(item)
            if recipe:
                return recipe
    return None

def extract_json_ld_recipe(html):
    soup = BeautifulSoup(html, "html.parser")
    scripts = soup.find_all("script", type="application/ld+json")
    for script in scripts:
        try:
            data = json.loads(script.string or "")
            recipe = find_recipe_in_json(data)
            if recipe:
                return recipe
        except Exception:
            continue
    return None

def parse_instructions(instructions_data):
    steps = []
    if isinstance(instructions_data, str):
        steps.append(instructions_data)
    elif isinstance(instructions_data, list):
        for item in instructions_data:
            if isinstance(item, str):
                steps.append(item)
            elif isinstance(item, dict):
                if item.get("@type") == "HowToSection":
                    elements = item.get("itemListElement") or []
                    for elem in elements:
                        if isinstance(elem, dict) and elem.get("@type") == "HowToStep":
                            steps.append(elem.get("text") or elem.get("name") or "")
                elif item.get("@type") == "HowToStep":
                    steps.append(item.get("text") or item.get("name") or "")
                elif "text" in item:
                    steps.append(item.get("text") or "")
    return [clean_html_text(s) for s in steps if clean_html_text(s)]

def extract_wprm_recipe(html):
    soup = BeautifulSoup(html, "html.parser")
    recipe_container = soup.find(class_="wprm-recipe-container")
    if not recipe_container:
        return None
        
    recipe = {}
    name_el = recipe_container.find(class_="wprm-recipe-name")
    recipe["name"] = clean_html_text(name_el.get_text(strip=True)) if name_el else "Unknown Recipe"
    
    servings_el = recipe_container.find(class_="wprm-recipe-servings")
    recipe["servings"] = servings_el.get_text(strip=True) if servings_el else ""
    
    prep_el = recipe_container.find(class_="wprm-recipe-prep_time")
    recipe["prep_time"] = prep_el.get_text(strip=True) if prep_el else ""
    cook_el = recipe_container.find(class_="wprm-recipe-cook_time")
    recipe["cook_time"] = cook_el.get_text(strip=True) if cook_el else ""
    total_el = recipe_container.find(class_="wprm-recipe-total_time")
    recipe["total_time"] = total_el.get_text(strip=True) if total_el else ""
    
    image_el = recipe_container.find("img")
    image_url = ""
    if image_el:
        image_url = image_el.get("data-lazy-src") or image_el.get("src") or ""
    recipe["image_url"] = image_url
    
    ingredients = []
    ing_elements = recipe_container.find_all(class_="wprm-recipe-ingredient")
    for ing in ing_elements:
        amount_el = ing.find(class_="wprm-recipe-ingredient-amount")
        unit_el = ing.find(class_="wprm-recipe-ingredient-unit")
        name_el = ing.find(class_="wprm-recipe-ingredient-name")
        notes_el = ing.find(class_="wprm-recipe-ingredient-notes")
        
        amount = amount_el.get_text(strip=True) if amount_el else ""
        unit = unit_el.get_text(strip=True) if unit_el else ""
        name = name_el.get_text(strip=True) if name_el else ""
        notes = notes_el.get_text(strip=True) if notes_el else ""
        
        full_ing = clean_html_text(f"{amount} {unit} {name}")
        if notes:
            full_ing += f" ({clean_html_text(notes)})"
        ingredients.append(full_ing)
    recipe["ingredients"] = ingredients
    
    instructions = []
    inst_elements = recipe_container.find_all(class_="wprm-recipe-instruction")
    for inst in inst_elements:
        text_el = inst.find(class_="wprm-recipe-instruction-text")
        text = text_el.get_text(strip=True) if text_el else inst.get_text(strip=True)
        text = clean_html_text(text)
        if text:
            instructions.append(text)
    recipe["instructions"] = instructions
    
    return recipe

def extract_recipe_scrapers(html, url, supported_only=True):
    if not RECIPE_SCRAPERS_AVAILABLE:
        return None
    if not url or not (url.startswith("http://") or url.startswith("https://")):
        return None

    try:
        scraper = scrape_html(html, org_url=url, supported_only=supported_only)
    except (WebsiteNotImplementedError, RecipeScrapersExceptions, Exception):
        return None

    recipe = {}
    try:
        recipe["name"] = clean_html_text(scraper.title()) or "Unknown Recipe"
    except Exception:
        recipe["name"] = "Unknown Recipe"

    servings = ""
    try:
        yields_val = scraper.yields()
        if yields_val:
            m = re.search(r'\d+', str(yields_val))
            servings = m.group(0) if m else str(yields_val)
    except Exception:
        pass
    recipe["servings"] = servings

    try:
        recipe["prep_time"] = format_minutes_to_duration(scraper.prep_time())
    except Exception:
        recipe["prep_time"] = ""

    try:
        recipe["cook_time"] = format_minutes_to_duration(scraper.cook_time())
    except Exception:
        recipe["cook_time"] = ""

    try:
        recipe["total_time"] = format_minutes_to_duration(scraper.total_time())
    except Exception:
        recipe["total_time"] = ""

    try:
        img = scraper.image()
        if isinstance(img, list) and img:
            img = img[0]
        if isinstance(img, dict):
            img = img.get("url") or ""
        recipe["image_url"] = urllib.parse.urljoin(url, img) if img else ""
    except Exception:
        recipe["image_url"] = ""

    try:
        ingredients = scraper.ingredients() or []
        if isinstance(ingredients, str):
            ingredients = [ingredients]
        recipe["ingredients"] = [
            clean_html_text(i) for i in ingredients if clean_html_text(i)
        ]
    except Exception:
        recipe["ingredients"] = []

    try:
        instructions = scraper.instructions_list()
        if not instructions and hasattr(scraper, "instructions"):
            raw_inst = scraper.instructions() or ""
            instructions = [s.strip() for s in raw_inst.split("\n") if s.strip()]
        recipe["instructions"] = [
            clean_html_text(s) for s in instructions if clean_html_text(s)
        ]
    except Exception:
        recipe["instructions"] = []

    try:
        cat = scraper.category()
        if isinstance(cat, list) and cat:
            cat = cat[0]
        recipe["category"] = str(cat or "")
    except Exception:
        recipe["category"] = ""

    if not recipe.get("ingredients"):
        return None

    return recipe

def parse_json_ld_recipe_data(recipe_json, source_url):
    if not recipe_json:
        return None
    recipe_data = {}
    recipe_data["name"] = clean_html_text(recipe_json.get("name")) or "Unknown Recipe"

    yield_val = recipe_json.get("recipeYield")
    if isinstance(yield_val, list) and yield_val:
        yield_val = yield_val[0]
    servings = ""
    if yield_val:
        m = re.search(r'\d+', str(yield_val))
        if m:
            servings = m.group(0)
        else:
            servings = str(yield_val)
    recipe_data["servings"] = servings

    recipe_data["prep_time"] = parse_iso_duration(recipe_json.get("prepTime"))
    recipe_data["cook_time"] = parse_iso_duration(recipe_json.get("cookTime"))
    recipe_data["total_time"] = parse_iso_duration(recipe_json.get("totalTime"))

    img_data = recipe_json.get("image")
    image_url = ""
    if isinstance(img_data, list) and img_data:
        first_item = img_data[0]
        if isinstance(first_item, dict):
            image_url = first_item.get("url") or ""
        else:
            image_url = first_item
    elif isinstance(img_data, dict):
        image_url = img_data.get("url") or ""
    elif isinstance(img_data, str):
        image_url = img_data
    if image_url:
        recipe_data["image_url"] = urllib.parse.urljoin(source_url, image_url)
    else:
        recipe_data["image_url"] = ""

    recipe_data["ingredients"] = [
        clean_html_text(i)
        for i in (recipe_json.get("recipeIngredient") or [])
        if clean_html_text(i)
    ]
    recipe_data["instructions"] = parse_instructions(recipe_json.get("recipeInstructions"))

    category_json = recipe_json.get("recipeCategory")
    if isinstance(category_json, list) and category_json:
        category_json = category_json[0]
    recipe_data["category"] = str(category_json or "")
    return recipe_data

def scrape_recipe(html, source_url):
    # 1. Try recipe-scrapers for supported domains
    recipe_data = extract_recipe_scrapers(html, source_url, supported_only=True)
    if recipe_data and recipe_data.get("ingredients"):
        print("Successfully parsed recipe via recipe-scrapers.")
        return recipe_data

    # 2. Try JSON-LD Schema
    recipe_json = extract_json_ld_recipe(html)
    if recipe_json:
        recipe_data = parse_json_ld_recipe_data(recipe_json, source_url)
        if recipe_data and recipe_data.get("ingredients"):
            print("Successfully parsed recipe via JSON-LD Schema.")
            return recipe_data

    # 3. Try Fallback WPRM BeautifulSoup
    recipe_data = extract_wprm_recipe(html)
    if recipe_data and recipe_data.get("ingredients"):
        print("Successfully parsed recipe via WPRM BeautifulSoup fallback.")
        return recipe_data

    # 4. Try recipe-scrapers wild mode
    recipe_data = extract_recipe_scrapers(html, source_url, supported_only=False)
    if recipe_data and recipe_data.get("ingredients"):
        print("Successfully parsed recipe via recipe-scrapers (wild mode).")
        return recipe_data

    return None

def download_file(url, output_path, timeout=20):
    """Download a binary file using browser headers, falling back to curl on 401/403/429."""
    req = urllib.request.Request(url, headers=BROWSER_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            with open(output_path, "wb") as f:
                f.write(response.read())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429) and _fetch_via_curl(url, output_path=output_path):
            return
        raise


def download_image(url, output_path):
    """Download an image file to output_path."""
    download_file(url, output_path)

def tag_cookware(step_text):
    keywords = sorted(COMMON_COOKWARE_KEYWORDS, key=len, reverse=True)
    for kw in keywords:
        step_text = _replace_outside_tags(step_text, rf'\b{re.escape(kw)}\b', f"#{kw}{{}}")
    return step_text

def compile_cooklang(recipe_data, source_url):
    lines = []
    lines.append("---")
    lines.append(f"source: {source_url}")
    
    servings = recipe_data.get("servings")
    if servings:
        m_serv = re.search(r'\d+', str(servings))
        if m_serv:
            lines.append(f"servings: {int(m_serv.group(0))}")
        else:
            lines.append(f"servings: {servings}")
        
    prep_time = recipe_data.get("prep_time")
    if prep_time:
        lines.append(f"prep time: {prep_time}")
    cook_time = recipe_data.get("cook_time")
    if cook_time:
        lines.append(f"cook time: {cook_time}")
    total_time = recipe_data.get("total_time")
    if total_time:
        lines.append(f"total time: {total_time}")
    lines.append("---")
    lines.append("")
    
    cleaned_steps = [
        clean_html_text(s)
        for s in recipe_data.get("instructions", [])
        if clean_html_text(s)
    ]
    # Check if instructions already have inlined ingredients
    has_inline_ingredients = any("@" in step for step in cleaned_steps)
    if not has_inline_ingredients:
        parsed_items = []
        for ing in recipe_data.get("ingredients", []):
            parsed = parse_ingredient(ing)
            m_tag = re.match(r'^(@([^{]+)\{[^}]*\})(?:\s*\((.+)\))?$', parsed)
            if not m_tag:
                continue
            parsed_items.append({
                "name": m_tag.group(2),
                "tag": m_tag.group(1),
                "notes": (m_tag.group(3) or "").strip(),
                "full": parsed,
                "used": False,
            })

        # Sort items by name length descending to match longest names first
        sorted_items = sorted(parsed_items, key=lambda x: len(x["name"]), reverse=True)

        compiled_steps = []
        for step in cleaned_steps:
            step_clean = format_time_range(step)
            step_clean = tag_cookware(step_clean)

            for item in sorted_items:
                if item["used"]:
                    continue
                notes = item["notes"]
                if notes and notes.lower() not in step_clean.lower():
                    replacement = f"{item['tag']} ({notes})"
                else:
                    replacement = item["tag"]
                new_step = _replace_outside_tags(
                    step_clean,
                    rf'\b{re.escape(item["name"])}\b',
                    replacement,
                    count=1,
                )
                if new_step != step_clean:
                    step_clean = new_step
                    item["used"] = True

            compiled_steps.append(step_clean)

        unmatched = [item["full"] for item in parsed_items if not item["used"]]
        if unmatched:
            compiled_steps.insert(0, f"Gather and measure: {', '.join(unmatched)}.")

        for step_clean in compiled_steps:
            lines.append(step_clean)
            lines.append("")
    else:
        for step in cleaned_steps:
            lines.append(step)
            lines.append("")
        
    return "\n".join(lines).rstrip() + "\n"

def main():
    parser = argparse.ArgumentParser(description="Scrape a recipe from a URL and save as CookLang (.cook) and image.")
    parser.add_argument("url", help="Recipe webpage URL or local HTML file path")
    parser.add_argument("-c", "--category", help="Category folder override")
    parser.add_argument("-s", "--source-url", help="Source URL (if url is a local file)")
    
    args = parser.parse_args()
    
    source_url = args.source_url or args.url
    
    # 0. Check if YouTube URL
    recipe_data = None
    if is_youtube_url(args.url):
        print(f"Detected YouTube URL or video ID. Extracting recipe for {args.url}...")
        recipe_data = extract_youtube_recipe(args.url, category_override=args.category)
        source_url = recipe_data.get("source_url", source_url)
    else:
        print(f"Fetching {args.url}...")
        html = fetch_html(args.url)
        recipe_data = scrape_recipe(html, source_url)

        # Fallback to browserless if recipe was not parsed and browserless was not used initially
        browserless_env = os.environ.get("BROWSERLESS_URL", "http://localhost:3000")
        is_protected_site = any(domain in args.url for domain in ["allrecipes.com", "nytimes.com", "cooking.nytimes.com"])
        if (not recipe_data or not recipe_data.get("ingredients")) and args.url.startswith("http") and browserless_env and not is_protected_site:
            print("No recipe parsed from direct fetch. Retrying via Browserless...", file=sys.stderr)
            bl_html = fetch_via_browserless(args.url, browserless_env)
            if bl_html and bl_html != html:
                recipe_data = scrape_recipe(bl_html, source_url)
        
    if not recipe_data or not recipe_data.get("ingredients"):
        print("Error: Could not parse recipe from the webpage.")
        sys.exit(1)
        
    # Resolve category
    category = args.category
    if not category:
        category = resolve_category(recipe_data.get("category") or recipe_data.get("name"))
        
    # Format Title/Filename (clean special characters)
    title = recipe_data.get("name")
    filename = "".join(c for c in title if c.isalnum() or c in " -_").strip()
    
    # Directories
    target_dir = os.path.join("cook", category)
    os.makedirs(target_dir, exist_ok=True)
    
    cook_path = os.path.join(target_dir, f"{filename}.cook")
    jpg_path = os.path.join(target_dir, f"{filename}.jpg")
    
    # Save Cooklang file
    cook_content = compile_cooklang(recipe_data, source_url)
    with open(cook_path, "w", encoding="utf-8") as f:
        f.write(cook_content)
    print(f"Saved Cooklang recipe to {cook_path}")
    
    # Save Image
    image_url = recipe_data.get("image_url")
    if image_url:
        try:
            print(f"Downloading recipe image from {image_url}...")
            download_image(image_url, jpg_path)
            print(f"Saved image to {jpg_path}")
        except Exception as e:
            print(f"Warning: Could not download image: {e}")
            
    print("Recipe import complete!")

if __name__ == "__main__":
    main()
