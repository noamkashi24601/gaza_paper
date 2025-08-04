import pandas as pd
import os


def merge_nyt_csv_files():
    """
    Merges two NYT CSV files into one file
    """

    # File paths
    file1_path = "/Users/noamkashi/Documents/the_gaza_paper/nyt_data_1999-2005_20250801_2028.csv"
    file2_path = "/Users/noamkashi/Documents/the_gaza_paper/nyt_data_2006-2023_20250801_1719.csv"

    # Check if files exist
    if not os.path.exists(file1_path):
        print(f"Error: File {file1_path} not found")
        return

    if not os.path.exists(file2_path):
        print(f"Error: File {file2_path} not found")
        return

    try:
        print("Reading first file (1999-2005)...")
        df1 = pd.read_csv(file1_path)
        print(f"Loaded {len(df1)} rows from first file")

        print("Reading second file (2006-2023)...")
        df2 = pd.read_csv(file2_path)
        print(f"Loaded {len(df2)} rows from second file")

        # Check if structure is the same
        if list(df1.columns) != list(df2.columns):
            print("Warning: Columns in the two files are not identical!")
            print(f"File 1 columns: {list(df1.columns)}")
            print(f"File 2 columns: {list(df2.columns)}")

        # Merge the data
        print("Merging data...")
        merged_df = pd.concat([df1, df2], ignore_index=True)

        # Remove duplicates if any
        initial_rows = len(merged_df)
        merged_df = merged_df.drop_duplicates()
        final_rows = len(merged_df)

        if initial_rows != final_rows:
            print(f"Removed {initial_rows - final_rows} duplicate rows")

        # Save merged file
        output_path = "/Users/noamkashi/Documents/the_gaza_paper/nyt_data_full.csv"
        print(f"Saving merged file to: {output_path}")
        merged_df.to_csv(output_path, index=False)

        print(f"Completed successfully! Merged file contains {len(merged_df)} rows")

        # Display additional information about the data
        print("\nMerged file information:")
        print(f"Number of columns: {len(merged_df.columns)}")
        print(f"Column names: {list(merged_df.columns)}")

    except Exception as e:
        print(f"Error processing files: {str(e)}")


import pandas as pd
import re
from typing import List, Dict, Tuple
import numpy as np


def map_nyt_to_guardian_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Maps NYT column names to Guardian column names for compatibility
    """
    # Create column mapping
    column_mapping = {
        # Keep existing columns that match
        'id': 'id',
        'web_title': 'web_title',
        'web_publication_date': 'web_publication_date',
        'section_name': 'section_name',
        'web_url': 'web_url',
        'word_count': 'word_count',

        # Map NYT-specific columns to Guardian equivalents
        'lead_paragraph_clean': 'body_text_clean',  # Main text content
        'abstract_clean': 'standfirst_clean',  # Summary/standfirst

        # Keep NYT-specific columns that don't have Guardian equivalents
        'subsection_name': 'subsection_name',
        'uri': 'uri',
        'type_of_material': 'type_of_material',
        'document_type': 'document_type',
        'news_desk': 'news_desk',
        'byline': 'byline',
        'lead_paragraph': 'lead_paragraph',
        'abstract': 'abstract',
        'snippet': 'snippet',
        'print_headline': 'print_headline',
        'snippet_clean': 'snippet_clean',
        'keywords_subject': 'keywords_subject',
        'keywords_glocations': 'keywords_glocations',
        'keywords_persons': 'keywords_persons',
        'keywords_organizations': 'keywords_organizations',
        'year': 'year',
        'month': 'month',
        'day_of_week': 'day_of_week'
    }

    # Create new dataframe with mapped columns
    mapped_df = df.copy()

    # Rename columns according to mapping
    columns_to_rename = {}
    for old_col, new_col in column_mapping.items():
        if old_col in mapped_df.columns and old_col != new_col:
            columns_to_rename[old_col] = new_col

    mapped_df = mapped_df.rename(columns=columns_to_rename)

    print(f"Column mapping completed:")
    print(f"- Mapped lead_paragraph_clean -> body_text_clean")
    print(f"- Mapped abstract_clean -> standfirst_clean")
    print(f"- Kept {len(mapped_df.columns)} total columns")

    return mapped_df


class GazaDualKeywordFilter:
    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()

        # Strong keywords - those used in original Guardian API search
        self.strong_keywords = [
            'gaza', 'gaza strip', 'gaza city', 'rafah', 'khan younis',
            'beit hanoun', 'jabaliya', 'deir al-balah'
        ]

        # Weak keywords - additional terms for data cleaning
        self.weak_keywords = [
            # Palestinian locations (general)
            'palestine', 'west bank' 'middle east', 'levant',



            # Cultural figures (non-political)
            'edward said', 'mahmoud darwish', 'ghassan kanafani', 'fadwa tuqan',
            'palestinian', 'palestinians', 'arab', 'arabic', 'bedouin',

            # Cultural and religious terms
            'mosque', 'muslim',
            'islam',  'ramadan', 'eid', 'quran'

            # Institutions and universities
             'al-azhar', 'birzeit'

            # Historical and cultural terms
            'ottoman', 'mandate', 'crusades', 'byzantine', 'ancient', 'archaeology', 'unesco',


            # Soft economic and social terms
            'agriculture', 'farming', 'olive', 'citrus', 'fishing', 'fishermen',
            'market', 'bazaar', 'trade', 'commerce', 'tourism', 'pilgrimage',

            # Geological and natural terms
            'desert', 'oasis', 'valley', 'mountain', 'river', 'sea', 'coast',
            'climate', 'weather', 'water', 'drought',

            # Linguistic terms
            'semitic', 'aramaic', 'phoenician', 'canaanite', 'philistine',

            # Gaza-specific infrastructure
            'gaza beach', 'gaza port', 'erez crossing', 'kerem shalom', 'karni crossing'
        ]

        # Combined keywords for general analysis
        self.all_keywords = self.strong_keywords + self.weak_keywords

        # Convert to lowercase for searching
        self.strong_keywords_lower = [kw.lower() for kw in self.strong_keywords]
        self.weak_keywords_lower = [kw.lower() for kw in self.weak_keywords]
        self.all_keywords_lower = [kw.lower() for kw in self.all_keywords]

    def count_keywords_in_text(self, text: str, keyword_list: List[str]) -> Tuple[int, List[str], List[int]]:
        """
        Count specific keywords in text and return their positions
        """
        if not text or pd.isna(text):
            return 0, [], []

        text_lower = text.lower()
        words = text_lower.split()

        found_keywords = []
        keyword_positions = []

        for i, word in enumerate(words):
            # Search for keywords in word or phrases
            for keyword in keyword_list:
                if ' ' in keyword:  # Multi-word phrase
                    keyword_words = keyword.split()
                    if i + len(keyword_words) <= len(words):
                        text_slice = ' '.join(words[i:i + len(keyword_words)])
                        if text_slice == keyword:
                            found_keywords.append(keyword)
                            keyword_positions.append(i)
                else:  # Single word
                    if keyword in word:  # Allows partial matching (gaza in gazans)
                        found_keywords.append(keyword)
                        keyword_positions.append(i)

        # Remove duplicates while preserving positions
        unique_keywords = []
        unique_positions = []
        seen = set()

        for kw, pos in zip(found_keywords, keyword_positions):
            if kw not in seen:
                unique_keywords.append(kw)
                unique_positions.append(pos)
                seen.add(kw)

        return len(unique_keywords), unique_keywords, unique_positions

    def check_keyword_distance_among_three(self, positions: List[int], min_distance: int = 15) -> bool:
        """
        Check that among any 3 keywords, at least one pair is min_distance words apart
        """
        if len(positions) < 3:
            return len(positions) >= 2 and self.check_keyword_distance(positions, min_distance)

        positions_sorted = sorted(positions)

        # Check all possible combinations of 3 keywords
        for i in range(len(positions_sorted) - 2):
            three_positions = positions_sorted[i:i + 3]
            # Check all pairs within these 3 positions
            if (three_positions[1] - three_positions[0] >= min_distance or
                    three_positions[2] - three_positions[1] >= min_distance or
                    three_positions[2] - three_positions[0] >= min_distance):
                return True

        return False

    def check_keyword_distance(self, positions: List[int], min_distance: int = 15) -> bool:
        """
        Check that at least two keywords are at least min_distance words apart
        """
        if len(positions) < 2:
            return False

        positions_sorted = sorted(positions)

        for i in range(len(positions_sorted)):
            for j in range(i + 1, len(positions_sorted)):
                if positions_sorted[j] - positions_sorted[i] >= min_distance:
                    return True

        return False

    def analyze_articles(self) -> pd.DataFrame:
        """
        Analyze all articles based on strong and weak keywords
        """
        results = []

        for idx, row in self.df.iterrows():
            # Analyze title with strong keywords only
            title_strong_count, title_strong_keywords, title_strong_positions = \
                self.count_keywords_in_text(row.get('web_title', ''), self.strong_keywords_lower)

            # Analyze title with all keywords
            title_all_count, title_all_keywords, title_all_positions = \
                self.count_keywords_in_text(row.get('web_title', ''), self.all_keywords_lower)

            # Analyze body with all keywords
            body_all_count, body_all_keywords, body_all_positions = \
                self.count_keywords_in_text(row.get('body_text_clean', ''), self.all_keywords_lower)

            # Analyze standfirst with all keywords
            standfirst_all_count, standfirst_all_keywords, standfirst_all_positions = \
                self.count_keywords_in_text(row.get('standfirst_clean', ''), self.all_keywords_lower)

            # Overall summary (all keywords)
            all_keywords_found = list(set(title_all_keywords + body_all_keywords + standfirst_all_keywords))
            total_keyword_count = len(all_keywords_found)

            # Check distance requirement with all keywords (need at least 3 keywords total)
            if total_keyword_count >= 3:
                # Combine all positions for distance check
                all_positions = body_all_positions + \
                                [-10 + i for i in range(len(title_all_positions))] + \
                                [-5 + i for i in range(len(standfirst_all_positions))]

                has_distance_requirement = self.check_keyword_distance_among_three(all_positions, min_distance=15)
            else:
                has_distance_requirement = False

            # Check if title has at least 1 strong keyword
            title_strong_qualifies = title_strong_count >= 1

            result = {
                'article_id': row.get('id', idx),
                'title': row.get('web_title', ''),
                'section': row.get('section_name', ''),
                'date': row.get('web_publication_date', ''),
                'url': row.get('web_url', ''),
                'title_strong_count': title_strong_count,
                'title_all_count': title_all_count,
                'body_all_count': body_all_count,
                'standfirst_all_count': standfirst_all_count,
                'total_keyword_count': total_keyword_count,
                'strong_keywords_in_title': '; '.join(title_strong_keywords),
                'all_keywords_found': '; '.join(all_keywords_found),
                'has_distance_requirement': has_distance_requirement,
                'title_strong_qualifies': title_strong_qualifies,
                'all_positions': all_positions if total_keyword_count >= 3 else [],
                'word_count': row.get('word_count', 0)
            }

            results.append(result)

        return pd.DataFrame(results)

    def filter_articles(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Filter articles based on the two criteria:
        1. 3+ keywords total with distance requirement (15+ words apart among any 3)
        2. OR 1+ strong keywords in title
        """
        # Analyze articles
        analysis_df = self.analyze_articles()

        print(f"Starting analysis of {len(analysis_df)} articles...")

        # Basic statistics
        print(f"\nKeyword count distribution (all keywords):")
        print(f"0 keywords: {len(analysis_df[analysis_df['total_keyword_count'] == 0])}")
        print(f"1-2 keywords: {len(analysis_df[analysis_df['total_keyword_count'].between(1, 2)])}")
        print(f"3-5 keywords: {len(analysis_df[analysis_df['total_keyword_count'].between(3, 5)])}")
        print(f"6+ keywords: {len(analysis_df[analysis_df['total_keyword_count'] >= 6])}")

        print(f"\nStrong keywords in title distribution:")
        print(f"0 strong keywords: {len(analysis_df[analysis_df['title_strong_count'] == 0])}")
        print(f"1+ strong keywords: {len(analysis_df[analysis_df['title_strong_count'] >= 1])}")

        print(f"\nDistance requirement met (3+ keywords): {len(analysis_df[analysis_df['has_distance_requirement']])}")

        # Apply filtering criteria
        # Criterion 1: 3+ keywords with distance requirement
        criterion_1 = (analysis_df['total_keyword_count'] >= 3) & analysis_df['has_distance_requirement']

        # Criterion 2: 1+ strong keywords in title
        criterion_2 = analysis_df['title_strong_qualifies']

        # Combined: either criterion 1 OR criterion 2
        final_mask = criterion_1 | criterion_2

        filtered_analysis = analysis_df[final_mask]

        print(f"\n=== FILTERING RESULTS ===")
        print(f"Criterion 1 (3+ keywords + distance): {len(analysis_df[criterion_1])}")
        print(f"Criterion 2 (1+ strong keywords in title): {len(analysis_df[criterion_2])}")
        print(f"Articles meeting either criterion: {len(filtered_analysis)}")
        print(f"Articles meeting BOTH criteria: {len(analysis_df[criterion_1 & criterion_2])}")

        # Merge with original data
        original_filtered = self.df[self.df.index.isin(filtered_analysis.index)]

        return filtered_analysis, original_filtered

    def get_sample_for_review(self, analysis_df: pd.DataFrame, n_per_category: int = 5) -> pd.DataFrame:
        """
        Create sample for manual review categorized by filtering criteria
        """
        samples = []

        # Create categories based on filtering criteria
        criterion_1 = (analysis_df['total_keyword_count'] >= 3) & analysis_df['has_distance_requirement']
        criterion_2 = analysis_df['title_strong_qualifies']

        categories = [
            (criterion_1 & criterion_2, "Both criteria"),
            (criterion_1 & ~criterion_2, "Only distance criteria"),
            (~criterion_1 & criterion_2, "Only title criteria"),
            (~criterion_1 & ~criterion_2 & (analysis_df['total_keyword_count'] > 0),
             "Neither criteria (but has keywords)"),
            (analysis_df['total_keyword_count'] == 0, "No keywords")
        ]

        for mask, label in categories:
            category_df = analysis_df[mask]

            if not category_df.empty:
                sample = category_df.sample(min(n_per_category, len(category_df)))
                sample = sample.copy()
                sample['category'] = label
                samples.append(sample)

        if samples:
            return pd.concat(samples)[['title', 'section', 'total_keyword_count',
                                       'title_strong_count', 'strong_keywords_in_title',
                                       'has_distance_requirement', 'title_strong_qualifies',
                                       'category', 'url']]
        else:
            return pd.DataFrame()


def analyze_and_filter_nyt_data(csv_file_path: str):
    """
    Main function to analyze and filter NYT data with dual keyword criteria
    """
    # Load data with error handling
    print("Loading data...")
    try:
        # Try standard loading first
        df = pd.read_csv(csv_file_path)
        print(f"Loaded {len(df)} articles")
    except pd.errors.ParserError as e:
        print(f"Parser error encountered: {e}")
        print("Trying alternative loading methods...")

        # Try with different parameters
        try:
            # Method 1: Skip bad lines
            df = pd.read_csv(csv_file_path, on_bad_lines='skip')
            print(f"Loaded {len(df)} articles (skipped bad lines)")
        except:
            try:
                # Method 2: Use python engine with more flexible parsing
                df = pd.read_csv(csv_file_path, engine='python', quoting=3, on_bad_lines='skip')
                print(f"Loaded {len(df)} articles (python engine, skipped bad lines)")
            except:
                try:
                    # Method 3: Most permissive - skip bad lines and use different quoting
                    df = pd.read_csv(csv_file_path,
                                     engine='python',
                                     quoting=3,
                                     on_bad_lines='skip',
                                     sep=',',
                                     error_bad_lines=False,
                                     warn_bad_lines=True)
                    print(f"Loaded {len(df)} articles (most permissive method)")
                except Exception as final_error:
                    print(f"All loading methods failed. Final error: {final_error}")
                    print("Try manually inspecting the CSV file")
                    return None, None

    # Map NYT columns to Guardian column structure
    print("\n=== MAPPING COLUMNS ===")
    df = map_nyt_to_guardian_columns(df)

    # Create filter
    filter_obj = GazaDualKeywordFilter(df)

    print(f"\n=== KEYWORD CATEGORIES ===")
    print(f"Strong keywords ({len(filter_obj.strong_keywords)}): {', '.join(filter_obj.strong_keywords)}")
    print(f"Weak keywords ({len(filter_obj.weak_keywords)}): {', '.join(filter_obj.weak_keywords[:10])}...")
    print(f"Total keywords: {len(filter_obj.all_keywords)}")

    # Apply filtering
    print(f"\n=== APPLYING DUAL CRITERIA FILTER ===")
    print(f"Criterion 1: 3+ total keywords with distance requirement (15+ words apart)")
    print(f"Criterion 2: 1+ strong keywords in title")
    print(f"Article passes if it meets EITHER criterion")

    analysis_df, filtered_df = filter_obj.filter_articles()

    # Save results
    base_name = csv_file_path.replace('.csv', '')

    # Save full analysis
    analysis_file = f"{base_name}_dual_keyword_analysis.csv"
    analysis_df.to_csv(analysis_file, index=False)
    print(f"\nSaved full analysis to: {analysis_file}")

    # Save filtered data
    filtered_file = "nyt_data_cleaned.csv"
    filtered_df.to_csv(filtered_file, index=False)
    print(f"Saved filtered articles to: {filtered_file}")

    # Sample for review
    sample_df = filter_obj.get_sample_for_review(analysis_df, n_per_category=8)
    if not sample_df.empty:
        sample_file = f"{base_name}_dual_review_sample.csv"
        sample_df.to_csv(sample_file, index=False)
        print(f"Saved review sample to: {sample_file}")

    # Final statistics
    print(f"\n=== FINAL STATISTICS ===")
    print(f"Original articles: {len(df)}")
    print(f"Filtered articles: {len(filtered_df)} ({(len(filtered_df) / len(df)) * 100:.1f}%)")

    if len(filtered_df) > 0:
        print(f"\nFiltered data by section:")
        print(filtered_df['section_name'].value_counts().head(10))

        if 'web_publication_date' in filtered_df.columns:
            filtered_df['web_publication_date'] = pd.to_datetime(filtered_df['web_publication_date'])
            print(
                f"\nDate range: {filtered_df['web_publication_date'].min()} to {filtered_df['web_publication_date'].max()}")

            if 'year' in filtered_df.columns:
                print(f"\nArticles by year:")
                print(filtered_df['year'].value_counts().sort_index())

    return analysis_df, filtered_df


# Usage
if __name__ == "__main__":
    # Replace with your file path
    csv_file = "nyt_data_full.csv"

    # Run analysis with dual criteria
    analysis, filtered = analyze_and_filter_nyt_data(csv_file)