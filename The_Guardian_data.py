import requests
import pandas as pd
import json
import time
from datetime import datetime, timedelta
import logging
from bs4 import BeautifulSoup
from typing import List, Dict
import random

# הגדר logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GuardianScraper:
    def __init__(self, api_keys: List[str]):
        self.api_keys = api_keys
        self.current_key_index = 0
        self.api_key = self.api_keys[self.current_key_index]
        self.base_url = "https://content.guardianapis.com"
        self.session = requests.Session()
        self.request_count = 0
        self.requests_per_key = 950  # מעט פחות מ-1000 ליתר ביטחון

    def switch_api_key(self):
        """
        החלפת מפתח API לאחר מיצוי המכסה
        """
        if self.current_key_index < len(self.api_keys) - 1:
            self.current_key_index += 1
            self.api_key = self.api_keys[self.current_key_index]
            self.request_count = 0
            logger.info(f"Switched to API key #{self.current_key_index + 1}: {self.api_key[:8]}...")
            logger.info(f"Reset request counter. Remaining keys: {len(self.api_keys) - self.current_key_index - 1}")
            return True
        else:
            logger.error("All API keys have been exhausted!")
            return False

    def check_and_switch_key(self):
        """
        בדיקה אם צריך להחליף מפתח לפי מספר הקריאות
        """
        if self.request_count >= self.requests_per_key:
            logger.warning(f"Reached {self.request_count} requests on current key. Switching...")
            if not self.switch_api_key():
                raise Exception("All API keys exhausted. Cannot continue.")
            # המתנה נוספת אחרי החלפת מפתח
            time.sleep(10 + random.uniform(0, 5))

    def make_request_with_retry(self, url: str, params: dict, max_retries: int = 5) -> dict:
        """
        בקשה עם retry logic ו-exponential backoff וניהול מפתחות
        """
        # בדוק אם צריך להחליף מפתח לפני הבקשה
        self.check_and_switch_key()

        for attempt in range(max_retries):
            try:
                # עדכן מפתח ב-params
                params['api-key'] = self.api_key
                response = self.session.get(url, params=params)

                if response.status_code == 429:
                    # Rate limit - נסה להחליף מפתח
                    logger.warning(f"Rate limit hit on key #{self.current_key_index + 1}")
                    if self.switch_api_key():
                        logger.info("Switched key due to rate limit. Retrying immediately...")
                        params['api-key'] = self.api_key
                        continue
                    else:
                        # אם אין יותר מפתחות, חכה זמן רב
                        wait_time = (2 ** attempt) * 5 + random.uniform(0, 5)
                        logger.warning(f"No more keys available. Attempt {attempt + 1}/{max_retries}. "
                                       f"Waiting {wait_time:.2f} seconds...")
                        time.sleep(wait_time)
                        continue

                response.raise_for_status()

                # הגדל מונה הקריאות רק אם הבקשה הצליחה
                self.request_count += 1
                logger.debug(
                    f"Request successful. Count: {self.request_count}/{self.requests_per_key} for key #{self.current_key_index + 1}")

                return response.json()

            except requests.exceptions.RequestException as e:
                if attempt == max_retries - 1:
                    raise e

                wait_time = (2 ** attempt) * 3 + random.uniform(0, 3)
                logger.warning(f"Request failed. Attempt {attempt + 1}/{max_retries}. "
                               f"Error: {e}. Waiting {wait_time:.2f} seconds...")
                time.sleep(wait_time)

        raise Exception(f"Failed after {max_retries} attempts")

    def search_articles(self,
                        query: str,
                        from_date: str,
                        to_date: str,
                        page_size: int = 50) -> List[Dict]:
        """
        חיפוש כתבות בGuardian API עם rate limiting
        """
        all_articles = []
        page = 1
        total_pages = 1

        while page <= total_pages:
            params = {
                'q': query,
                'from-date': from_date,
                'to-date': to_date,
                'page': page,
                'page-size': page_size,
                'show-fields': 'all',
                'show-tags': 'all',
                'order-by': 'oldest',
                'api-key': self.api_key
            }

            try:
                data = self.make_request_with_retry(f"{self.base_url}/search", params)

                if data['response']['status'] != 'ok':
                    logger.error(f"API Error: {data}")
                    break

                articles = data['response']['results']
                all_articles.extend(articles)

                total_pages = data['response']['pages']

                logger.info(f"Query: '{query}' [{from_date} to {to_date}] - "
                            f"Page {page}/{total_pages}, "
                            f"articles in page: {len(articles)}, "
                            f"total so far: {len(all_articles)}, "
                            f"API calls: {self.request_count}/{self.requests_per_key} (Key #{self.current_key_index + 1})")

                page += 1

                # המתנה ארוכה יותר בין דפים (3-8 שניות)
                time.sleep(5 + random.uniform(0, 3))

            except Exception as e:
                logger.error(f"Failed to get page {page} for query '{query}' [{from_date} to {to_date}]: {e}")
                break

        logger.info(f"Total articles downloaded for '{query}' [{from_date} to {to_date}]: {len(all_articles)}")
        return all_articles

    def generate_date_ranges(self, start_year: int, end_date: str) -> List[tuple]:
        """
        יצירת טווחי תאריכים של חצי שנה
        """
        ranges = []
        start_date = datetime(start_year, 1, 1)
        end_datetime = datetime.strptime(end_date, "%Y-%m-%d")

        current_date = start_date

        while current_date < end_datetime:
            # חצי שנה ראשון: ינואר-יוני
            if current_date.month == 1:
                range_end = datetime(current_date.year, 6, 30)
            # חצי שנה שני: יולי-דצמבר
            else:
                range_end = datetime(current_date.year, 12, 31)

            # וודא שלא עוברים את התאריך הסופי
            if range_end > end_datetime:
                range_end = end_datetime

            ranges.append((
                current_date.strftime("%Y-%m-%d"),
                range_end.strftime("%Y-%m-%d")
            ))

            # עבור לחצי השנה הבא
            if current_date.month == 1:
                current_date = datetime(current_date.year, 7, 1)
            else:
                current_date = datetime(current_date.year + 1, 1, 1)

        return ranges

    def clean_html(self, html_text: str) -> str:
        """
        ניקוי HTML tags מטקסט
        """
        if not html_text:
            return ""
        try:
            soup = BeautifulSoup(html_text, 'html.parser')
            return soup.get_text()
        except:
            return html_text

    def extract_article_data(self, articles: List[Dict]) -> pd.DataFrame:
        """
        הפקת נתונים רלוונטיים מכתבות לDataFrame
        """
        extracted_data = []

        for article in articles:
            try:
                # נתונים בסיסיים
                data = {
                    'id': article.get('id', ''),
                    'web_title': article.get('webTitle', ''),
                    'web_publication_date': article.get('webPublicationDate', ''),
                    'section_id': article.get('sectionId', ''),
                    'section_name': article.get('sectionName', ''),
                    'web_url': article.get('webUrl', ''),
                    'api_url': article.get('apiUrl', ''),
                    'pillar_id': article.get('pillarId', ''),
                    'pillar_name': article.get('pillarName', ''),
                    'type': article.get('type', '')
                }

                # שדות נוספים מתוך fields
                fields = article.get('fields', {})
                data.update({
                    'headline': fields.get('headline', ''),
                    'byline': fields.get('byline', ''),
                    'standfirst': fields.get('standfirst', ''),
                    'body_html': fields.get('body', ''),
                    'trail_text': fields.get('trailText', ''),
                    'word_count': fields.get('wordcount', ''),
                    'commentable': fields.get('commentable', ''),
                    'production_office': fields.get('productionOffice', ''),
                    'publication': fields.get('publication', ''),
                    'body_text_raw': fields.get('bodyText', ''),
                    'char_count': fields.get('charCount', ''),
                    'thumbnail': fields.get('thumbnail', '')
                })

                # ניקוי HTML מהטקסט העיקרי
                data['body_text_clean'] = self.clean_html(data['body_html'])
                data['standfirst_clean'] = self.clean_html(data['standfirst'])
                data['trail_text_clean'] = self.clean_html(data['trail_text'])

                # עיבוד תגיות
                tags = article.get('tags', [])
                tag_types = {}
                for tag in tags:
                    tag_type = tag.get('type', 'unknown')
                    if tag_type not in tag_types:
                        tag_types[tag_type] = []
                    tag_types[tag_type].append(tag.get('webTitle', ''))

                data['tags_keyword'] = '; '.join(tag_types.get('keyword', []))
                data['tags_contributor'] = '; '.join(tag_types.get('contributor', []))
                data['tags_tone'] = '; '.join(tag_types.get('tone', []))
                data['tags_series'] = '; '.join(tag_types.get('series', []))

                extracted_data.append(data)

            except Exception as e:
                logger.error(f"Error processing article {article.get('id', 'unknown')}: {e}")
                continue

        df = pd.DataFrame(extracted_data)

        # המרת תאריכים
        if not df.empty and 'web_publication_date' in df.columns:
            df['web_publication_date'] = pd.to_datetime(df['web_publication_date'])
            df['year'] = df['web_publication_date'].dt.year
            df['month'] = df['web_publication_date'].dt.month
            df['day_of_week'] = df['web_publication_date'].dt.day_name()

        # המרת מספר מילים למספר
        if not df.empty and 'word_count' in df.columns:
            df['word_count'] = pd.to_numeric(df['word_count'], errors='coerce')

        return df

    def scrape_gaza_articles(self,
                             start_year: int = 1999,
                             end_date: str = "2023-10-06",
                             save_intermediate: bool = True) -> pd.DataFrame:
        """
        שליפת כל הכתבות על עזה מ-1999 עד אוקטובר 2023
        עם חלוקה לחצאי שנה והמתנות ארוכות
        """
        # כל מילות המפתח כפי שביקשת
        gaza_queries = [
            # Geographic locations (original)
            'Gaza'
    ]

        # יצירת טווחי תאריכים של חצי שנה
        date_ranges = self.generate_date_ranges(start_year, end_date)
        logger.info(f"Created {len(date_ranges)} date ranges (6-month periods)")

        all_articles = []
        total_combinations = len(gaza_queries) * len(date_ranges)
        current_combination = 0

        for query_idx, query in enumerate(gaza_queries):
            logger.info(f"\n=== Processing query {query_idx + 1}/{len(gaza_queries)}: '{query}' ===")

            query_articles = []

            for range_idx, (from_date, to_date) in enumerate(date_ranges):
                current_combination += 1

                logger.info(f"Combination {current_combination}/{total_combinations}: "
                            f"Query '{query}' for period {from_date} to {to_date}")

                try:
                    articles = self.search_articles(
                        query=query,
                        from_date=from_date,
                        to_date=to_date,
                        page_size=50
                    )

                    query_articles.extend(articles)
                    all_articles.extend(articles)

                    # המתנה בין טווחי תאריכים לאותה שאילתה (10-20 שניות)
                    if range_idx < len(date_ranges) - 1:  # לא בטווח האחרון
                        wait_time = 15 + random.uniform(0, 5)
                        logger.info(f"Waiting {wait_time:.1f} seconds before next date range...")
                        time.sleep(wait_time)

                except Exception as e:
                    logger.error(f"Failed to process query '{query}' for period {from_date}-{to_date}: {e}")
                    continue

            # שמירת קובץ ביניים לכל שאילתה
            if save_intermediate and query_articles:
                temp_df = self.extract_article_data(query_articles)
                safe_query_name = query.replace(' ', '_').replace('/', '_')
                temp_file = f"temp_guardian_{safe_query_name}_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
                temp_df.to_csv(temp_file, index=False, encoding='utf-8')
                logger.info(f"Saved intermediate file: {temp_file} ({len(temp_df)} articles)")

            # המתנה ארוכה בין שאילתות שונות (20-30 שניות)
            if query_idx < len(gaza_queries) - 1:  # לא בשאילתה האחרונה
                wait_time = 25 + random.uniform(0, 10)
                logger.info(f"Completed query '{query}'. Waiting {wait_time:.1f} seconds before next query...")
                time.sleep(wait_time)

        # הסרת כפילויות לפי ID
        unique_articles = {}
        for article in all_articles:
            article_id = article.get('id')
            if article_id and article_id not in unique_articles:
                unique_articles[article_id] = article

        logger.info(f"=== SCRAPING SUMMARY ===")
        logger.info(f"Total API requests made: {scraper.request_count}")
        logger.info(f"Current API key: #{scraper.current_key_index + 1}")
        logger.info(f"Total articles downloaded: {len(all_articles)}")
        logger.info(f"Unique articles after deduplication: {len(unique_articles)}")
        logger.info(f"Date ranges processed: {len(date_ranges)}")
        logger.info(f"Queries processed: {len(gaza_queries)}")

        # המרה ל-DataFrame
        df = self.extract_article_data(list(unique_articles.values()))

        return df


def main():
    # שני מפתחות API - החלף ביניהם לאחר 950 קריאות כל אחד
    API_KEYS = [
        "df6253ac-7a78-4045-95f8-7606f923e2be",
        "b67b0b6d-4393-433c-87a6-507d1744f7c2"
    ]

    logger.info("=== Guardian Gaza Articles Scraper ===")
    logger.info("Using comprehensive search with 6-month periods and automatic API key switching")
    logger.info(f"Available API Keys: {len(API_KEYS)}")
    for i, key in enumerate(API_KEYS):
        logger.info(f"  Key #{i + 1}: {key[:8]}...")
    logger.info(f"Will switch keys automatically after {950} requests each")

    # יצירת scraper עם רשימת מפתחות
    scraper = GuardianScraper(API_KEYS)

    # שליפת כתבות על עזה מ-1999 עד אוקטובר 2023
    logger.info("Starting Gaza articles scraping from 1999 to October 2023...")
    logger.info("Guardian API contains content from 1999 onwards only")
    logger.info("Using 6-month periods to reduce rate limiting issues")

    try:
        df = scraper.scrape_gaza_articles(
            start_year=1999,
            end_date="2023-10-06",
            save_intermediate=True
        )

        if df.empty:
            logger.error("No articles were downloaded!")
            return

        # שמירה לקובץ סופי
        output_file = f"guardian_gaza_complete_1999_2023_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
        df.to_csv(output_file, index=False, encoding='utf-8')

        logger.info(f"=== SUCCESS! ===")
        logger.info(f"Saved {len(df)} unique articles to {output_file}")

        # סטטיסטיקות בסיסיות
        print("\n=== FINAL STATISTICS ===")
        print(f"Total unique articles: {len(df)}")
        if not df.empty:
            print(f"Date range: {df['web_publication_date'].min()} to {df['web_publication_date'].max()}")
            print(f"\nArticles by year (top 15):")
            year_counts = df['year'].value_counts().sort_index()
            print(year_counts.head(15))
            print(f"\nArticles by section (top 10):")
            section_counts = df['section_name'].value_counts()
            print(section_counts.head(10))
            print(f"\nAverage word count: {df['word_count'].mean():.0f}")
            print(f"Total word count: {df['word_count'].sum():,.0f}")

    except Exception as e:
        logger.error(f"Scraping failed: {e}")
        logger.info(f"Total API requests made before failure: {scraper.request_count}")
        logger.info(f"Was using API key #{scraper.current_key_index + 1}")
        if scraper.current_key_index < len(scraper.api_keys) - 1:
            logger.info(f"Remaining unused keys: {len(scraper.api_keys) - scraper.current_key_index - 1}")
        else:
            logger.info("All API keys were used")


if __name__ == "__main__":
    main()