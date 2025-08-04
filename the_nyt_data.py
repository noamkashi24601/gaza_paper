import requests
import pandas as pd
import json
import time
from datetime import datetime
import logging
from typing import List, Dict
import re

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class NYTimesDataDownloader:
    def __init__(self):
        # API keys - will rotate when hitting rate limits
        self.api_keys = [
            'sGgP184g1bsqChTRKyGvwAnQW6b8N9MA',
            'GGt0pESR8cV8rBPlLKhfN1sLL8u9S6CA',
            "rujuRbNgLRFSGGtEAFzm1nd15yKum1pl",
            "5XVSBjMOIGUaTXQGu8VvbT5GxedxMIU4",
            "yqsz3PJxTSK3A8P5ZHFPMrHx2tXLQpdZ",
            "Dk94QRgg8yGZJJpsleR4lXJONQKlgiR8",
            "NhDRAAWd8mOhEQhCWm7GunKoylRGG4x2",
            "hPRChrhoALo7yuAnzIk59Ip8yzGHeIAQ",
            "CErtR2nZhoerSdhKprB84Egw9Y85XkH"
        ]

        self.current_key_index = 0
        self.current_api_key = self.api_keys[self.current_key_index]
        self.all_keys_exhausted = False

        self.base_url = "https://api.nytimes.com/svc/search/v2/articlesearch.json"
        self.session = requests.Session()
        self.delay_between_requests = 15  # Conservative delay
        self.delay_between_years = 20  # Delay between years

    def rotate_api_key(self):
        """Switch to the next API key"""
        if self.current_key_index < len(self.api_keys) - 1:
            self.current_key_index += 1
            self.current_api_key = self.api_keys[self.current_key_index]
            logger.info(f"Switching to API key #{self.current_key_index + 1}")
            print(f"🔄 Switched to API key #{self.current_key_index + 1}")
            return True
        else:
            logger.warning("All API keys exhausted!")
            print(f"❌ All {len(self.api_keys)} API keys have been exhausted!")
            self.all_keys_exhausted = True
            return False

    def search_articles_by_quarter(self, query: str, year: int, quarter: int, start_page: int = 0) -> List[Dict]:
        """Search articles for a specific quarter of a year"""
        # Define quarter date ranges
        quarter_dates = {
            1: (f"{year}0101", f"{year}0331"),  # Q1: Jan-Mar
            2: (f"{year}0401", f"{year}0630"),  # Q2: Apr-Jun
            3: (f"{year}0701", f"{year}0930"),  # Q3: Jul-Sep
            4: (f"{year}1001", f"{year}1231")  # Q4: Oct-Dec
        }

        begin_date, end_date = quarter_dates[quarter]

        all_articles = []
        page = start_page
        consecutive_empty_pages = 0
        rate_limit_retries = 0
        max_rate_limit_retries = 2  # Try 2 times before switching keys

        print(f"Searching {query} for {year} Q{quarter} ({begin_date}-{end_date}), starting from page {start_page}...")

        while page < 100 and not self.all_keys_exhausted:  # NYT limit
            params = {
                'q': query,
                'begin_date': begin_date,
                'end_date': end_date,
                'page': page,
                'sort': 'oldest',
                'fl': 'web_url,snippet,lead_paragraph,abstract,print_headline,headline,keywords,pub_date,document_type,news_desk,section_name,subsection_name,byline,type_of_material,_id,word_count,uri',
                'api-key': self.current_api_key
            }

            try:
                response = self.session.get(self.base_url, params=params)
                response.raise_for_status()

                data = response.json()

                if data['status'] != 'OK':
                    logger.error(f"API Error for {year} Q{quarter}, page {page}: {data}")
                    break

                articles = data['response'].get('docs', [])

                if not articles:
                    consecutive_empty_pages += 1
                    if consecutive_empty_pages >= 3:  # Stop after 3 consecutive empty pages
                        break
                else:
                    consecutive_empty_pages = 0
                    rate_limit_retries = 0  # Reset rate limit counter on success
                    all_articles.extend(articles)
                    print(f"Year {year} Q{quarter}, Page {page}: {len(articles)} articles, Total: {len(all_articles)}")

                page += 1
                time.sleep(self.delay_between_requests)

            except requests.exceptions.HTTPError as e:
                if "429" in str(e):  # Rate limit error
                    rate_limit_retries += 1
                    logger.warning(
                        f"Rate limit hit for {year} Q{quarter}, page {page}. Retry {rate_limit_retries}/{max_rate_limit_retries}.")

                    if rate_limit_retries > max_rate_limit_retries:
                        logger.info(f"Max retries reached. Switching API key...")
                        if not self.rotate_api_key():
                            # All keys exhausted
                            break
                        rate_limit_retries = 0  # Reset counter with new key
                        time.sleep(5)  # Short delay after key switch
                    else:
                        wait_time = 30 * rate_limit_retries  # 30, 60 seconds
                        logger.warning(f"Waiting {wait_time} seconds...")
                        time.sleep(wait_time)

                    # Don't increment page - retry the same page
                    continue
                else:
                    logger.error(f"HTTP Error for {year} Q{quarter}, page {page}: {e}")
                    break
            except Exception as e:
                logger.error(f"Error for {year} Q{quarter}, page {page}: {e}")
                break

        return all_articles

    def clean_html_and_extract_text(self, html_text: str) -> str:
        """Clean HTML tags"""
        if not html_text:
            return ""
        try:
            clean_text = re.sub('<[^<]+?>', '', html_text)
            clean_text = re.sub(r'\s+', ' ', clean_text).strip()
            return clean_text
        except:
            return html_text

    def extract_article_data(self, article: Dict) -> Dict:
        """Extract article data without filtering"""
        try:
            # Basic NYT data
            data = {
                'id': article.get('_id', ''),
                'web_title': article.get('headline', {}).get('main', '') if isinstance(article.get('headline'),
                                                                                       dict) else str(
                    article.get('headline', '')),
                'web_publication_date': article.get('pub_date', ''),
                'section_name': article.get('section_name', ''),
                'subsection_name': article.get('subsection_name', ''),
                'web_url': article.get('web_url', ''),
                'uri': article.get('uri', ''),
                'type_of_material': article.get('type_of_material', ''),
                'document_type': article.get('document_type', ''),
                'news_desk': article.get('news_desk', ''),
                'byline': article.get('byline', {}).get('original', '') if isinstance(article.get('byline'),
                                                                                      dict) else str(
                    article.get('byline', '')),
                'lead_paragraph': article.get('lead_paragraph', ''),
                'abstract': article.get('abstract', ''),
                'snippet': article.get('snippet', ''),
                'word_count': article.get('word_count', ''),
                'print_headline': article.get('print_headline', '')
            }

            # Clean text fields
            data['lead_paragraph_clean'] = self.clean_html_and_extract_text(data['lead_paragraph'])
            data['abstract_clean'] = self.clean_html_and_extract_text(data['abstract'])
            data['snippet_clean'] = self.clean_html_and_extract_text(data['snippet'])

            # Process keywords
            keywords = article.get('keywords', [])
            keyword_types = {}
            for keyword in keywords:
                keyword_name = keyword.get('name', 'unknown')
                keyword_value = keyword.get('value', '')
                if keyword_name not in keyword_types:
                    keyword_types[keyword_name] = []
                keyword_types[keyword_name].append(keyword_value)

            data['keywords_subject'] = '; '.join(keyword_types.get('subject', []))
            data['keywords_glocations'] = '; '.join(keyword_types.get('glocations', []))
            data['keywords_persons'] = '; '.join(keyword_types.get('persons', []))
            data['keywords_organizations'] = '; '.join(keyword_types.get('organizations', []))

            return data

        except Exception as e:
            logger.error(f"Error extracting article data: {e}")
            return {}

    def get_year_range_from_user(self) -> tuple:
        """Get year range from user"""
        while True:
            try:
                print(f"\n🎯 NYT Data Downloader")
                print(f"Available years: 1999-2023")
                print(f"")

                start_year = int(input("Enter starting year (1999-2023): ").strip())
                end_year = int(input("Enter ending year (1999-2023): ").strip())

                if 1999 <= start_year <= 2023 and 1999 <= end_year <= 2023:
                    if start_year <= end_year:
                        return start_year, end_year
                    else:
                        print("❌ Starting year must be less than or equal to ending year")
                else:
                    print("❌ Years must be between 1999 and 2023")

            except ValueError:
                print("❌ Please enter valid numbers")
            except KeyboardInterrupt:
                print("\n👋 Goodbye!")
                exit()

    def download_data(self, start_year: int = None, end_year: int = None) -> pd.DataFrame:
        """Download data with multiple API keys"""

        if start_year is None or end_year is None:
            start_year, end_year = self.get_year_range_from_user()

        all_articles = []
        total_processed = 0
        years_completed = []

        # Create years list
        years = list(range(start_year, min(end_year + 1, 2024)))  # Stop at 2023
        total_years = len(years)

        # Summary data for progress tracking
        year_summary = []

        print(f"\n🚀 Starting NYT data downloader with {len(self.api_keys)} API keys")
        print(f"📅 Processing {total_years} years from {start_year} to {end_year}")
        print(f"🔑 Current API key: #{self.current_key_index + 1}")
        print(f"📊 Each year will be split into 4 quarters to avoid 1000-result limit")
        print(f"⏱️  Estimated time: {total_years * 20} minutes")

        for i, year in enumerate(years, 1):
            if self.all_keys_exhausted:
                print(f"\n⚠️  All API keys exhausted. Stopping at year {year}")
                break

            print(f"\n=== YEAR {year} ({i}/{total_years}) ===")

            try:
                year_articles = []
                year_total = 0

                # Search each quarter separately
                for quarter in [1, 2, 3, 4]:
                    if self.all_keys_exhausted:
                        print(f"\n⚠️  All API keys exhausted. Stopping at {year} Q{quarter}")
                        break

                    print(f"\n--- {year} Q{quarter} ---")
                    quarter_articles = self.search_articles_by_quarter("Gaza", year, quarter)

                    if not quarter_articles:
                        print(f"No articles found for {year} Q{quarter}")
                        continue

                    print(f"Found {len(quarter_articles)} articles for {year} Q{quarter}")
                    year_articles.extend(quarter_articles)
                    year_total += len(quarter_articles)

                    # Small delay between quarters
                    if quarter < 4 and not self.all_keys_exhausted:
                        print(f"⏳ Waiting 10 seconds before next quarter...")
                        time.sleep(10)

                if not year_articles:
                    print(f"No articles found for year {year}")
                    year_summary.append({
                        'year': year,
                        'articles_count': 0
                    })
                    years_completed.append(year)
                    continue

                print(f"Total articles found for {year}: {year_total}")

                # Extract data from all articles for this year
                year_processed = 0

                for j, article in enumerate(year_articles):
                    if j % 100 == 0:  # Print progress every 100 articles
                        print(f"Processing article {j + 1}/{len(year_articles)} for year {year}...")

                    total_processed += 1
                    article_data = self.extract_article_data(article)

                    if article_data:
                        all_articles.append(article_data)
                        year_processed += 1

                year_summary.append({
                    'year': year,
                    'articles_count': year_processed
                })
                years_completed.append(year)

                print(f"✅ Year {year} complete: {year_processed} articles collected from {year_total} raw articles")
                print(f"📊 Running total: {len(all_articles)} articles from {total_processed} processed")

                # Extra delay between years
                if i < total_years and not self.all_keys_exhausted:  # Don't delay after the last year
                    print(f"⏳ Waiting {self.delay_between_years} seconds before next year...")
                    time.sleep(self.delay_between_years)

            except Exception as e:
                logger.error(f"Error processing year {year}: {e}")
                continue

        # Print summary
        print(f"\n📈 YEAR-BY-YEAR SUMMARY")
        for summary in year_summary:
            print(f"{summary['year']}: {summary['articles_count']} articles")

        # Remove duplicates by ID
        print(f"\n🔄 Removing duplicates from {len(all_articles)} articles...")
        unique_articles = {}
        for i, article in enumerate(all_articles):
            if i % 500 == 0:
                print(f"Deduplicating: {i}/{len(all_articles)}")

            article_id = article.get('id')
            if article_id and article_id not in unique_articles:
                unique_articles[article_id] = article

        print(f"\n🎉 FINAL RESULTS")
        print(f"Total processed: {total_processed}")
        print(f"Unique articles collected: {len(unique_articles)}")
        print(f"Years completed: {years_completed}")

        # Convert to DataFrame
        df = pd.DataFrame(list(unique_articles.values()))

        if not df.empty:
            # Process dates
            df['web_publication_date'] = pd.to_datetime(df['web_publication_date'])
            df['year'] = df['web_publication_date'].dt.year
            df['month'] = df['web_publication_date'].dt.month
            df['day_of_week'] = df['web_publication_date'].dt.day_name()

            # Process word count
            df['word_count'] = pd.to_numeric(df['word_count'], errors='coerce')

        return df, years_completed


def main():
    # Create downloader
    downloader = NYTimesDataDownloader()

    print("🗞️  NYT DATA DOWNLOADER")
    print("Downloads all Gaza-related articles without filtering")
    print("Each year is split into 4 quarters to bypass 1000-result API limit")
    print(f"Using {len(downloader.api_keys)} API keys for resilience")

    # Download data with user input for year range
    df, years_completed = downloader.download_data()

    if df.empty:
        logger.error("No articles found!")
        return

    # Create filename with actual years downloaded
    if years_completed:
        years_str = f"{min(years_completed)}-{max(years_completed)}"
        if len(years_completed) < (max(years_completed) - min(years_completed) + 1):
            # Some years missing, be more specific
            years_str = "_".join(map(str, sorted(years_completed)))
    else:
        years_str = "no_years"

    timestamp = datetime.now().strftime('%Y%m%d_%H%M')
    output_file = f"nyt_data_{years_str}_{timestamp}.csv"
    df.to_csv(output_file, index=False, encoding='utf-8')

    print(f"\n💾 Saved {len(df)} articles to {output_file}")

    # Statistics
    print(f"\n📊 FINAL STATISTICS")
    print(f"Total articles: {len(df)}")
    if not df.empty:
        print(f"Date range: {df['web_publication_date'].min()} to {df['web_publication_date'].max()}")

        print(f"\nArticles by year:")
        yearly_counts = df['year'].value_counts().sort_index()
        for year, count in yearly_counts.items():
            print(f"{year}: {count}")

        print(f"\nTop sections:")
        print(df['section_name'].value_counts().head(10))


if __name__ == "__main__":
    main()
the_nyt_data.py