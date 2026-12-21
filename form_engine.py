import random
import re
import time
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


def _launch_browser(p, headless: bool = False):
    """Launches system Google Chrome first, falling back to Microsoft Edge."""
    for channel in ("chrome", "msedge"):
        try:
            return p.chromium.launch(channel=channel, headless=headless)
        except Exception:
            continue

    # Final fallback if running in a dev environment with bundled Chromium
    try:
        return p.chromium.launch(headless=headless)
    except Exception as exc:
        raise RuntimeError(
            "Could not find Google Chrome or Microsoft Edge on this PC. "
            "Please install either browser and try again."
        ) from exc


def normalize_form_url(raw_url: str) -> str:
    """Converts any Google Form URL (/edit, ?usp=..., etc.) into a clean /viewform URL."""
    url = raw_url.strip()
    if not url:
        return ""
    if not url.startswith("http"):
        url = "https://" + url

    match = re.search(r"(https?://docs\.google\.com/forms/d/(?:e/)?[a-zA-Z0-9_-]+)", url)
    if match:
        return f"{match.group(1)}/viewform"

    url = re.sub(r"/(edit|viewform|formResponse).*$", "", url)
    return url.rstrip("/") + "/viewform"


def _extract_card_title(card) -> str:
    """Extracts the clean question title from a Google Form listitem card."""
    heading = card.locator('[role="heading"]')
    if heading.count() > 0:
        title = heading.first.inner_text().strip()
        title = re.sub(r"\s*\*\s*$", "", title).replace("\n", " ").strip()
        if title:
            return title

    lines = [line.strip() for line in card.inner_text().splitlines() if line.strip()]
    return lines[0] if lines else "Untitled Question"


def _select_dropdown_option(page, card, target_label: str | None = None):
    """Opens a Google Forms listbox dropdown and picks either a specific label or a random valid option."""
    listbox = card.locator('[role="listbox"]').first
    listbox.click()
    page.wait_for_timeout(350)

    options = page.locator('div[role="option"]')
    valid_indices = []
    matched_idx = None

    for i in range(options.count()):
        opt = options.nth(i)
        if not opt.is_visible():
            continue

        text = opt.inner_text().strip()
        if not text or text.lower() == "choose":
            continue

        valid_indices.append(i)
        if target_label and text == target_label:
            matched_idx = i

    if matched_idx is not None:
        options.nth(matched_idx).click()
    elif valid_indices:
        options.nth(random.choice(valid_indices)).click()
    else:
        page.keyboard.press("Escape")

    page.wait_for_timeout(250)


def _quick_dummy_fill(page):
    """Fills visible fields minimally just to advance past 'Next' during form scanning."""
    cards = page.locator('div[role="listitem"]')
    for i in range(cards.count()):
        card = cards.nth(i)
        radios = card.locator('[role="radio"]')
        checkboxes = card.locator('[role="checkbox"]')
        listboxes = card.locator('[role="listbox"]')
        textboxes = card.locator('input[type="text"], textarea')

        if radios.count() > 0:
            radios.first.click()
        elif checkboxes.count() > 0:
            checkboxes.first.click()
        elif listboxes.count() > 0:
            _select_dropdown_option(page, card)
        elif textboxes.count() > 0:
            textboxes.first.fill("test")


def scan_google_form(raw_url: str, headless: bool = False, log_callback=print) -> list[dict]:
    """
    Opens the Google Form, steps through all pages (clicking 'Next'),
    and extracts every question's title, page number, type, and options.
    """
    url = normalize_form_url(raw_url)
    if not url:
        raise ValueError("Please enter a valid Google Form URL.")

    questions_data = []

    with sync_playwright() as p:
        browser = _launch_browser(p, headless=headless)
        page = browser.new_page()
        try:
            log_callback(f"Opening form: {url}")
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_timeout(2000)

            page_num = 1
            while True:
                log_callback(f"Scanning Page {page_num}...")
                cards = page.locator('div[role="listitem"]')
                count = cards.count()

                if count == 0:
                    raise RuntimeError(
                        "No questions detected. If the form requires sign-in, turn off Headless Mode and check the URL."
                    )

                for i in range(count):
                    card = cards.nth(i)
                    title = _extract_card_title(card)

                    radios = card.locator('[role="radio"]')
                    checkboxes = card.locator('[role="checkbox"]')
                    listboxes = card.locator('[role="listbox"]')
                    textboxes = card.locator('input[type="text"], textarea')

                    if radios.count() > 0:
                        options = []
                        for r in range(radios.count()):
                            lbl = (
                                radios.nth(r).get_attribute("aria-label")
                                or radios.nth(r).inner_text().strip()
                            )
                            if lbl:
                                options.append(lbl)

                        questions_data.append(
                            {
                                "page": page_num,
                                "title": title,
                                "type": "radio",
                                "options": options,
                                "pool": list(options),
                            }
                        )
                    elif checkboxes.count() > 0:
                        options = []
                        for c in range(checkboxes.count()):
                            lbl = (
                                checkboxes.nth(c).get_attribute("aria-label")
                                or checkboxes.nth(c).inner_text().strip()
                            )
                            if lbl:
                                options.append(lbl)

                        questions_data.append(
                            {
                                "page": page_num,
                                "title": title,
                                "type": "checkbox",
                                "options": options,
                                "pool": list(options),
                            }
                        )
                    elif listboxes.count() > 0:
                        listboxes.first.click()
                        page.wait_for_timeout(350)
                        opts = page.locator('div[role="option"]')
                        options = []
                        for o in range(opts.count()):
                            if opts.nth(o).is_visible():
                                txt = opts.nth(o).inner_text().strip()
                                if txt and txt.lower() != "choose":
                                    options.append(txt)

                        page.keyboard.press("Escape")
                        page.wait_for_timeout(200)

                        questions_data.append(
                            {
                                "page": page_num,
                                "title": title,
                                "type": "dropdown",
                                "options": options,
                                "pool": list(options),
                            }
                        )
                    elif textboxes.count() > 0:
                        questions_data.append(
                            {
                                "page": page_num,
                                "title": title,
                                "type": "text",
                                "options": [],
                                "pool": ["Sample response 1", "Sample response 2"],
                            }
                        )

                next_btn = page.get_by_role("button", name="Next", exact=True)
                if next_btn.count() > 0 and next_btn.first.is_visible():
                    _quick_dummy_fill(page)
                    next_btn.first.click()
                    page.wait_for_timeout(1200)
                    page_num += 1
                else:
                    break

            log_callback(
                f"Scan complete! Found {len(questions_data)} questions across {page_num} page(s)."
            )
            return questions_data

        finally:
            browser.close()


def _fill_page_from_config(page, page_questions: list[dict]):
    """Fills all question cards on the current page using user-defined pools."""
    cards = page.locator('div[role="listitem"]')
    count = cards.count()

    if count == 0:
        raise RuntimeError("Couldn't detect Google Forms question cards on this page.")

    for i in range(count):
        card = cards.nth(i)
        title = _extract_card_title(card)

        q_cfg = next((q for q in page_questions if q["title"] == title), None)
        if q_cfg is None and i < len(page_questions):
            q_cfg = page_questions[i]

        pool = [
            item.strip()
            for item in (q_cfg.get("pool", []) if q_cfg else [])
            if item.strip()
        ]

        radios = card.locator('[role="radio"]')
        checkboxes = card.locator('[role="checkbox"]')
        listboxes = card.locator('[role="listbox"]')
        textboxes = card.locator('input[type="text"], textarea')

        if radios.count() > 0:
            if pool:
                chosen_label = random.choice(pool)
                target_radio = card.locator(f'[role="radio"][aria-label="{chosen_label}"]')
                if target_radio.count() > 0:
                    target_radio.first.click()
                else:
                    radios.nth(random.randrange(radios.count())).click()
            else:
                radios.nth(random.randrange(radios.count())).click()

        elif checkboxes.count() > 0:
            total = checkboxes.count()
            if pool:
                k = random.randint(1, min(4, len(pool)))
                chosen_labels = random.sample(pool, k=k)
                clicked_any = False
                for lbl in chosen_labels:
                    target_cb = card.locator(f'[role="checkbox"][aria-label="{lbl}"]')
                    if target_cb.count() > 0:
                        target_cb.first.click()
                        clicked_any = True
                if not clicked_any:
                    checkboxes.nth(random.randrange(total)).click()
            else:
                picks = random.sample(range(total), k=random.randint(1, min(4, total)))
                for idx in picks:
                    checkboxes.nth(idx).click()

        elif listboxes.count() > 0:
            chosen_label = random.choice(pool) if pool else None
            _select_dropdown_option(page, card, chosen_label)

        elif textboxes.count() > 0:
            answer = random.choice(pool) if pool else "Synthetic test response."
            textboxes.first.fill(answer)


def run_submissions(
    raw_url: str,
    target_count: int,
    questions_config: list[dict],
    stop_flag_fn,
    headless: bool = False,
    log_callback=print,
    progress_callback=None,
):
    """Runs the submission loop dynamically across any number of pages."""
    url = normalize_form_url(raw_url)
    completed = 0

    pages_map: dict[int, list[dict]] = {}
    for q in questions_config:
        p_num = int(q.get("page", 1))
        pages_map.setdefault(p_num, []).append(q)

    with sync_playwright() as p:
        browser = _launch_browser(p, headless=headless)
        page = browser.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_timeout(1800)

            while completed < target_count:
                if stop_flag_fn():
                    log_callback("Stopped by user.")
                    break

                current_page_num = 1

                while True:
                    if stop_flag_fn():
                        break

                    page_qs = pages_map.get(current_page_num, [])
                    _fill_page_from_config(page, page_qs)
                    page.wait_for_timeout(500)

                    next_btn = page.get_by_role("button", name="Next", exact=True)
                    submit_btn = page.get_by_role("button", name="Submit", exact=True)

                    if next_btn.count() > 0 and next_btn.first.is_visible():
                        next_btn.first.click()
                        page.wait_for_timeout(900)
                        current_page_num += 1
                    elif submit_btn.count() > 0 and submit_btn.first.is_visible():
                        submit_btn.first.click()
                        page.wait_for_timeout(1600)
                        break
                    else:
                        raise RuntimeError("Neither 'Next' nor 'Submit' button was found.")

                if stop_flag_fn():
                    break

                success_text = page.get_by_text("Your response has been recorded", exact=False)
                success_text.wait_for(state="visible", timeout=10000)

                completed += 1
                log_callback(f"Confirmed submission {completed}/{target_count}")
                if progress_callback:
                    progress_callback(completed, target_count)

                if completed >= target_count or stop_flag_fn():
                    break

                another = page.get_by_role("link", name="Submit another response", exact=False)
                another.wait_for(state="visible", timeout=10000)
                another.click()
                page.wait_for_timeout(1200)

                time.sleep(random.uniform(2.0, 4.0))

        except PlaywrightTimeoutError:
            log_callback("Stopped safely: A page element or confirmation timed out.")
        except Exception as exc:
            log_callback(f"Stopped due to error: {exc}")
        finally:
            log_callback(f"Finished. Total confirmed submissions: {completed}")
            browser.close()
