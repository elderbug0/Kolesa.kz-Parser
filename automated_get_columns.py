import requests
import json
import os
import time
import threading
from tqdm import tqdm
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

STATE_FILE = "car_catalog_state.json"
FINAL_FILE = "full_car_catalog_structured.json"
COOKIE_UPDATE_INTERVAL_HOURS = 1

PHONE_NUMBER = "PHONE"
PASSWORD = "PASSWORD"

# --- Proxy and Headers ---
PROXY_HOST = ""
PROXY_PORT = ""
PROXY_USER = ""
PROXY_PASS = ""

proxy_url = f"http://{PROXY_USER}:{PROXY_PASS}@{PROXY_HOST}:{PROXY_PORT}"
proxies = {
    "http": proxy_url,
    "https": proxy_url,
}

headers = {
    'App-Platform': 'frontend',
    'Origin': 'https://kolesa.kz',
    'Priority': 'u=1, i',
    'Referer': 'https://kolesa.kz/',
    'Sec-Ch-Ua': '"Not)A;Brand";v="8", "Chromium";v="138", "Google Chrome";v="138"',
    'Sec-Ch-Ua-Mobile': '?0',
    'Sec-Ch-Ua-Platform': '"Windows"',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36',
    'Authorization': 'YOUR AUTH TOKEN HERE',
}

GLOBAL_COOKIES = {}
COOKIES_LOCK = threading.Lock()
initial_cookies_ready = threading.Event()

def update_cookies():

    tqdm.write("Attempting to fetch fresh cookies using Playwright with automated login...")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False) # Keep headless=False to observe
            context = browser.new_context(user_agent=headers['User-Agent'])
            page = context.new_page()

            login_url = "https://kolesa.kz/a/new/?cat=auto.car" # A generic page that prompts login
            tqdm.write(f"   Navigating to login page: {login_url}")
            page.goto(login_url, wait_until="domcontentloaded", timeout=60000)

            tqdm.write(" automated login...")


            phone_input_selector = "#login"
            tqdm.write(f"   Waiting for phone number input: {phone_input_selector}")
            page.wait_for_selector(phone_input_selector, timeout=30000)
            page.locator(phone_input_selector).fill(PHONE_NUMBER)
            tqdm.write("   Phone number entered.")
            time.sleep(1) 
            continue_button_selector = 'button:has-text("Продолжить")'
            page.locator(continue_button_selector).click()
            tqdm.write("   'Continue' button clicked.")


            password_input_selector = "#password"
            tqdm.write(f"   Waiting for password input: {password_input_selector}")
            page.wait_for_selector(password_input_selector, timeout=30000)
            page.locator(password_input_selector).fill(PASSWORD)
            tqdm.write("   Password entered.")
            time.sleep(1) 

            login_button_selector = 'button:has-text("Вход")'
            page.locator(login_button_selector).click()
            tqdm.write("   'Login' button clicked.")
            

            tqdm.write("   Waiting for login to complete...")
            page.wait_for_timeout(10000) # Wait 10 seconds for cookies to be set

            # --- End of Automated Login Sequence ---

            tqdm.write("Attempting to extract cookies...")
            all_cookies = context.cookies()
            extracted_cookies = {
                cookie['name']: cookie['value']
                for cookie in all_cookies
                if cookie['name'] in ['klssid', 'kumd']
            }
            browser.close()

            with COOKIES_LOCK:
                if 'klssid' in extracted_cookies and 'kumd' in extracted_cookies:
                    GLOBAL_COOKIES.update(extracted_cookies)
                    tqdm.write("Cookies 'klssid' and 'kumd' updated successfully via automated login.")
                    if not initial_cookies_ready.is_set():
                        initial_cookies_ready.set()
                else:
                    tqdm.write("Failed to extract required cookies after automated login.")
                    if not initial_cookies_ready.is_set():
                        initial_cookies_ready.set()

    except PlaywrightTimeoutError as e:
        tqdm.write(f"Playwright timed out during login automation: {e}")
        if not initial_cookies_ready.is_set():
            initial_cookies_ready.set()
    except Exception as e:
        tqdm.write(f"An error occurred during Playwright cookie update: {e}")
        if not initial_cookies_ready.is_set():
            initial_cookies_ready.set()


def cookie_updater_thread(interval_seconds):
    tqdm.write("Cookie updater thread started.")
    update_cookies()

    while True:
        time.sleep(interval_seconds)
        tqdm.write(f"\n--[ HOURLY UPDATE ]--\nTriggering cookie refresh...")
        update_cookies()


def make_request(url, description, retries=5, delay=5):
    with COOKIES_LOCK:
        current_cookies = GLOBAL_COOKIES.copy()

    if not current_cookies:
        tqdm.write(f"  Cannot make request for '{description}'. Cookies are missing.")
        return None

    for attempt in range(retries):
        try:
            response = requests.get(url, headers=headers, cookies=current_cookies, proxies=proxies, timeout=100)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            tqdm.write(f"  Attempt {attempt + 1}/{retries} failed for '{description}'. Retrying in {delay}s... Error: {e}")
            if attempt < retries - 1:
                time.sleep(delay)
    tqdm.write(f"  All {retries} retries failed for '{description}'. Skipping.")
    return None

def get_all_makes():
    url = 'https://app.kolesa.kz/v1.1/publication/marks'
    tqdm.write(f"\nSTEP 1: Fetching all car makes...")
    data = make_request(url, "Get All Makes")
    if data:
        try:
            all_makes_list = []
            sections = data['data']['screen']['parameters'][0]['sections']
            for section in sections:
                all_makes_list.extend(section.get('items', []))
            tqdm.write(f"Success! Fetched and parsed {len(all_makes_list)} car makes.")
            return all_makes_list
        except (KeyError, IndexError, TypeError):
            tqdm.write("Error parsing makes data structure.")
    return None

def get_models_for_mark(mark_id):
    url = f'https://app.kolesa.kz/v1/publication/models?markId={mark_id}'
    return make_request(url, f"Get Models for Mark {mark_id}")

def get_years_for_model(model_id):
    url = f'https://app.kolesa.kz/v1/publication/years?modelId={model_id}'
    return make_request(url, f"Get Years for Model {model_id}")

def get_series_for_year(model_id, year):
    url = f'https://app.kolesa.kz/v1/publication/series?modelId={model_id}&year={year}'
    return make_request(url, f"Get Series for Model {model_id}, Year {year}")

def get_generations(model_id, year, body_id):
    url = f'https://app.kolesa.kz/v1/publication/generations?modelId={model_id}&year={year}&bodyId={body_id}'
    return make_request(url, f"Get Generations for Body {body_id}")

def get_modifications(model_id, body_id, generation_id):
    url = f'https://app.kolesa.kz/v1/publication/modifications?modelId={model_id}&bodyId={body_id}&generationId={generation_id}'
    return make_request(url, f"Get Modifications for Gen {generation_id}")

def structure_modifications(modifications_data):
    structured_data = {}
    try:
        mod_list = modifications_data['data']['screen']['parameters'][0]['modifications']
    except (KeyError, IndexError, TypeError):
        return structured_data

    for mod in mod_list:
        volume = mod.get('volume')
        specs = {item['name']: item['label'] for item in mod.get('items', []) if 'name' in item and 'label' in item}
        engine_type, transmission, drive = specs.get('fuel'), specs.get('transm'), specs.get('dWheel')

        if not all([volume is not None, engine_type, transmission, drive]): continue

        engine_type, transmission, drive = engine_type.capitalize(), transmission.capitalize(), drive.capitalize()
        transmission_list = structured_data.setdefault(engine_type, {}).setdefault(drive, {}).setdefault(transmission, [])

        if volume not in transmission_list:
            transmission_list.append(volume)
            transmission_list.sort()

    return structured_data

def load_state(filename):
    if os.path.exists(filename):
        tqdm.write(f"Found existing state file. Loading progress from '{filename}'...")
        with open(filename, 'r', encoding='utf-8') as f:
            return json.load(f)
    tqdm.write("No state file found. Starting from scratch.")
    return {}

def save_state(data, filename):
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


if __name__ == '__main__':
    updater_thread = threading.Thread(
        target=cookie_updater_thread,
        args=(COOKIE_UPDATE_INTERVAL_HOURS * 3600,),
        daemon=True
    )
    updater_thread.start()

    tqdm.write("\nWaiting for initial cookie fetch from Playwright...")
    ready = initial_cookies_ready.wait(timeout=180) 
    
    if not ready or not GLOBAL_COOKIES:
        tqdm.write("\nFATAL: Could not fetch initial cookies. Exiting.")
        exit()

    tqdm.write("Initial cookies are ready. Starting main scraping process.")
    
    full_catalog = load_state(STATE_FILE)
    all_makes = get_all_makes()

    if all_makes:
        tqdm.write("\nSTARTING DATA FETCH AND STRUCTURING\n")

        for make in tqdm(all_makes, desc="Overall Makes Progress", position=0, leave=True):
            make_id, make_name = make.get('id'), make.get('label')
            if not make_id: continue

            if make_name in full_catalog and full_catalog.get(make_name, {}).get('__completed__', False):
                tqdm.write(f"Skipping Make: {make_name} (already completed).")
                continue

            full_catalog.setdefault(make_name, {})

            models_data = get_models_for_mark(make_id)
            if models_data:
                raw_models_list = []
                try:
                    sections = models_data['data']['screen']['parameters'][0]['sections']
                    for section in sections: raw_models_list.extend(section.get('items', []))
                except (KeyError, IndexError):
                    tqdm.write(f"  Could not parse models for {make_name}. Skipping make.")
                    continue

                for model in tqdm(raw_models_list, desc=f"  Models for {make_name[:15]:<15}", position=1, leave=False):
                    model_id, model_name = model.get('id'), model.get('label')
                    if not model_id: continue

                    if model_name in full_catalog[make_name]:
                        tqdm.write(f"  Skipping Model: {make_name} {model_name} (already processed).")
                        continue

                    full_catalog[make_name][model_name] = {}
                    years_data = get_years_for_model(model_id)
                    if years_data:
                        years_list = years_data.get('data', {}).get('screen', {}).get('parameters', [{}])[0].get('items', [])

                        for year_option in tqdm(years_list, desc=f"    Years for {model_name[:15]:<15}", position=2, leave=False):
                            year_label = year_option.get('label')
                            if not year_label: continue

                            full_catalog[make_name][model_name][year_label] = {}
                            series_data = get_series_for_year(model_id, year_label)
                            if series_data:
                                series_list = series_data.get('data', {}).get('screen', {}).get('parameters', [{}])[0].get('items', [])

                                for series_option in tqdm(series_list, desc=f"      Bodies for {year_label}", position=3, leave=False):
                                    body_id, series_label = series_option.get('id'), series_option.get('label')
                                    if not body_id: continue

                                    full_catalog[make_name][model_name][year_label][series_label] = {}
                                    generations_data = get_generations(model_id, year_label, body_id)
                                    if generations_data:
                                        generations_list = generations_data.get('data', {}).get('screen', {}).get('parameters', [{}])[0].get('items', [])

                                        for gen_option in tqdm(generations_list, desc=f"        Generations", position=4, leave=False):
                                            gen_id, gen_label = gen_option.get('id'), gen_option.get('label')
                                            if not gen_id: continue

                                            modifications_data = get_modifications(model_id, body_id, gen_id)
                                            if modifications_data:
                                                structured_mods = structure_modifications(modifications_data)
                                                if structured_mods:
                                                    full_catalog[make_name][model_name][year_label][series_label][gen_label] = structured_mods
                                            time.sleep(0.4)
                                time.sleep(0.4)

                    tqdm.write(f"\n  Saving progress to '{STATE_FILE}' after completing model: {make_name} {model_name}\n")
                    save_state(full_catalog, STATE_FILE)

                full_catalog[make_name]['__completed__'] = True
                tqdm.write(f"\n  Marking make '{make_name}' as complete and saving state.\n")
                save_state(full_catalog, STATE_FILE)
            time.sleep(0.5)

        for make in full_catalog:
            full_catalog[make].pop('__completed__', None)
        final_output = {"options": full_catalog}
        save_state(final_output, FINAL_FILE)
        if os.path.exists(STATE_FILE):
            os.remove(STATE_FILE)
        tqdm.write(f"\nAll done! Complete structured catalog saved to '{FINAL_FILE}'")
        tqdm.write(f"State file '{STATE_FILE}' has been removed.")