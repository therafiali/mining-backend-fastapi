from .base import BaseScraper
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from datetime import datetime
import pandas as pd
import time
import os

# REMOTE_DRIVER = 'https://standalone-chrome-production-4a6a.up.railway.app'
REMOTE_DRIVER = os.getenv('REMOTE_DRIVER')


def scrape_grants():
    remote_address = REMOTE_DRIVER

    options = webdriver.ChromeOptions()
    driver = webdriver.Remote(
        command_executor=remote_address,
        options=options
    )

    # Initialize table_data outside the loop to accumulate data across pages
    table_data = []
    filtered_urls = []

    try:
        url = "https://www.grants.gov/search-grants"
        driver.get(url)
        time.sleep(3)
        driver.maximize_window()
        
        page_count = 0
        # Loop until enough data is extracted or no more "Next" button is found
        while len(driver.find_elements(By.TAG_NAME, "tr")) > 3:
            page_count += 1
            # @TODO: Remove this condition to scrape all pages
            if page_count == 2: # Set a limit for demonstration purposes
                print("Reached page limit.")
                break
            print(f"Scraping page {page_count}...")
            time.sleep(2)  # Adjust wait time as needed for page loading

            # **Scroll down here to ensure elements are loaded before clicking**
            body = driver.find_element(By.TAG_NAME, "body")
            body.send_keys(Keys.PAGE_DOWN)
            time.sleep(1)
            body.send_keys(Keys.END)
            time.sleep(2)
            body.send_keys(Keys.HOME)

            # Find the table element using XPath
            table_element = driver.find_element(By.XPATH, "//*[@id='__nuxt']/div[4]/div/div/div/div[2]/div[3]/table")

            # Extract table data from the current page and append to the accumulated data
            page_data = []

            links = driver.find_elements(By.TAG_NAME, "a")
            # Extract URLs containing "/search-results-detail/"
            for link in links:
                href = link.get_attribute("href")
                if href and "/search-results-detail/" in href:
                    filtered_urls.append(href)
            for row in table_element.find_elements(By.TAG_NAME, "tr"):
                row_data = []
                for cell in row.find_elements(By.TAG_NAME, "td"):
                    cell_text = cell.text.strip()
                    row_data.append(cell_text)
                page_data.append(row_data)
            # print(len(page_data), page_data)
            filtered_list = page_data[2:-1]
            print(len(filtered_list), filtered_list)
            table_data.extend(filtered_list)  # Append filtered_list to the overall table_data

            print(f"Total data extracted: {len(table_data)}")

            # Find and click "Next" button (adjust XPath if needed)
            next_button = driver.find_elements(By.XPATH, "//th[@class='bg-white']//span[@class='usa-pagination__link-text'][normalize-space()='Next']")
            print(f"Next button found: {bool(next_button)}")
            if next_button:
                body.send_keys(Keys.END)
                time.sleep(2)
                next_button[0].click()
                time.sleep(2)  # Adjust wait time after clicking "Next"
            else:
                print("No more pages to scrape.")
                break

        # Print final extracted data (optional)
        # print("Extracted table data:")
        # for row in table_data:
        #     print(row)

        print(f"Total pages scraped: {page_count}")
        print(f"Total data extracted: {len(table_data)}")
    except Exception as e:
        print(f"url: {url}")
        print(f"An error occurred: {e}")
    finally:
        driver.quit()
        print("Driver quit.")
        return table_data, filtered_urls
    

class GrantsScrape(BaseScraper):
    def __init__(self, **kwargs):
        super().__init__(name='grants', **kwargs)
        
    def start(self):
        print("Scraping Grants started...")
        data, urls = scrape_grants()
        
        column_names = ['Opportunity Number', 'Opportunity Title', 'Agency', 'Opportunity Status', 'Posted Date', 'Close Date']

        # Create DataFrame
        df = pd.DataFrame(data, columns=column_names)
        df['url'] = urls
        df
        
        data = df.to_dict(orient="records")    
        self.save(data)
        
    def save(self, data):
        collection = self.db["grants"]
        # add today's date to the data
        date = datetime.now()
        for item in data:
            item['date'] = date
        print('uploading data')
        collection.create_index([('name', 1)], unique=True)
        try: 
            collection.insert_many(data, ordered=False)
        except Exception as e:
            print("Duplicated found!")
        print("Data saved to MongoDB")
        
    def stop(self):
        print("Scraping Grants stopped...")
