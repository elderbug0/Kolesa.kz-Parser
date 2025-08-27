# Car Catalog Scraper

This Python script is a web scraper designed to extract a structured catalog of cars from the `kolesa.kz` website. It navigates through the site's nested categories (makes, models, years, bodies, generations, and modifications) to build a comprehensive JSON file containing detailed car specifications.

## Features

* **Automated Login**: Uses Playwright to handle the dynamic login process and obtain session cookies.
* **Hourly Cookie Refresh**: A dedicated thread automatically refreshes the authentication cookies to maintain the session during long scraping runs.
* **Progress Persistence**: Saves the scraping progress to a state file (`car_catalog_state.json`) to allow for resuming the process if it's interrupted.
* **Structured Output**: Organizes the extracted data into a clean, hierarchical JSON format (`full_car_catalog_structured.json`).
* **Error Handling**: Includes robust retry logic for API requests and graceful handling of network errors.
* **Progress Bars**: Utilizes `tqdm` to provide visual progress feedback for each stage of the scraping process.

## Prerequisites

To run this script, you need to have **Python 3.6** or newer installed.

You will also need to install the required Python libraries.

## Installation

1.  **Create a `requirements.txt` file** in the same directory as your script with the following content:
    ```
    requests
    tqdm
    playwright
    ```
2.  **Install the dependencies** by running this command in your terminal:
    ```sh
    pip install -r requirements.txt
    ```
3.  **Install the Playwright browsers**:
    ```sh
    playwright install
    ```
    This command is necessary to download the web browsers that Playwright will use for the automated login.

## Configuration

Before running the script, you must edit the following variables in the Python file.

* `PHONE_NUMBER`: Your phone number for `kolesa.kz` login.
* `PASSWORD`: Your password for `kolesa.kz` login.
* `PROXY_HOST`, `PROXY_PORT`, `PROXY_USER`, `PROXY_PASS`: Your proxy details if you are using a proxy.
* `Authorization`: Your `kolesa.kz` authorization token.

**Note**: Your script will attempt to log in automatically to obtain the necessary cookies, but you may still need to provide an Authorization token in the headers if required by the API.

## Usage

1.  Open your terminal or command prompt.
2.  Navigate to the directory where you saved the script.
3.  Run the script using the following command:
    ```sh
    python your_script_name.py
    ```
    The script will begin the scraping process, and you will see progress bars in the terminal.

## Output

Upon successful completion, the script will generate a file named `full_car_catalog_structured.json` in the same directory. This file will contain the complete, structured catalog of cars.

If the script is interrupted, the progress will be saved in `car_catalog_state.json`, and the next run will automatically resume from where it left off.

