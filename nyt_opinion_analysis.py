import pandas as pd


def create_opinion_csv(input_file, output_file='/Users/noamkashi/Documents/the_gaza_paper/nyt_opinion.csv'):
    """
    Creates a new CSV file containing only opinion articles with specified columns.

    Parameters:
    input_file (str): Path to the input CSV file
    output_file (str): Path for the output CSV file (default: 'nyt_opinion.csv')

    Returns:
    int: Number of rows in the created file
    """

    # Read the original file
    df = pd.read_csv(input_file)

    # Filter rows where section_name contains 'opinion' or 'Opinion'
    opinion_df = df[df['section_name'].isin(['opinion', 'Opinion'])]

    # Select the desired columns
    columns_to_keep = ['id', 'web_title', 'author', 'word_count', 'year', 'month', 'day_of_week']
    nyt_opinion = opinion_df[columns_to_keep]

    # Create the new CSV file
    nyt_opinion.to_csv(output_file, index=False)

    print(f"Created new file '{output_file}' with {len(nyt_opinion)} rows")
    print(f"Columns in the new file: {list(nyt_opinion.columns)}")

    return len(nyt_opinion)


import pandas as pd


def clean_author_column(df):
    """
    Cleans the author column by:
    1. Removing 'International Herald Tribune' string from author values
    2. Removing rows where author column is empty/null

    Parameters:
    df (pandas.DataFrame): The dataframe to clean

    Returns:
    pandas.DataFrame: Cleaned dataframe
    """

    # Make a copy to avoid modifying the original dataframe
    df_cleaned = df.copy()

    # Remove 'International Herald Tribune' from author column
    df_cleaned['author'] = df_cleaned['author'].str.replace('International Herald Tribune', '', regex=False)

    # Remove leading/trailing whitespace that might remain after string removal
    df_cleaned['author'] = df_cleaned['author'].str.strip()

    # Remove rows where author column is empty, null, or contains only whitespace
    df_cleaned = df_cleaned[df_cleaned['author'].notna()]  # Remove null values
    df_cleaned = df_cleaned[df_cleaned['author'].str.len() > 0]  # Remove empty strings

    print(f"Original rows: {len(df)}")
    print(f"Rows after cleaning: {len(df_cleaned)}")
    print(f"Removed {len(df) - len(df_cleaned)} rows")

    return df_cleaned


import pandas as pd
import re


def clean_author_name(name):
    """
    Cleans and normalizes a single author name.

    Parameters:
    name (str): The author name to clean

    Returns:
    str: Cleaned and normalized name, or None if invalid
    """

    if not name or pd.isna(name):
        return None

    # Convert to string and strip whitespace
    name = str(name).strip()

    # Remove trailing commas and periods
    name = re.sub(r'[,\.]+$', '', name)

    # Remove extra whitespace
    name = re.sub(r'\s+', ' ', name).strip()

    # Skip if empty after cleaning
    if not name:
        return None

    # Normalize case - convert to title case for consistency
    # This handles cases like "STANLEY A. WEISS" vs "Stanley A. Weiss"
    name = name.title()

    # Fix common title case issues (like "Mcdonald" -> "McDonald")
    name = re.sub(r'\bMc([a-z])', r'Mc\1'.upper(), name)
    name = re.sub(r'\bO\'([a-z])', lambda m: f"O'{m.group(1).upper()}", name)

    return name


def should_exclude_author(name):
    """
    Check if an author should be excluded from the list.

    Parameters:
    name (str): The author name to check

    Returns:
    bool: True if should be excluded, False otherwise
    """

    if not name:
        return True

    # List of exact names/patterns to exclude
    exclusions = [
        'The Ezra Klein Show',
        'Interview With Amr Moussa | Global Viewpoint / Tribune Media Services',
        'Olivier Roy | Global Viewpoint/Tribune Media Services'
    ]

    # Check for exact matches (case insensitive)
    for exclusion in exclusions:
        if name.lower() == exclusion.lower():
            return True

    return False


def clean_and_print_unique_authors(df):
    """
    Prints all unique author names from the author column with proper cleaning.
    Handles cases where multiple authors are separated by 'and' or commas,
    and normalizes names to avoid duplicates.

    Parameters:
    df (pandas.DataFrame): The dataframe containing the author column

    Returns:
    set: Set of unique author names
    """

    # Get all non-null author values
    authors = df['author'].dropna()

    # Set to store unique author names
    unique_authors = set()

    # Process each author entry
    for author_entry in authors:
        if pd.isna(author_entry) or author_entry == '':
            continue

        author_str = str(author_entry).strip()

        # Check if this entire entry should be excluded
        if should_exclude_author(author_str):
            continue

        # Split by different separators: 'and', commas
        names = []

        # First split by 'and' (case insensitive)
        if re.search(r'\s+and\s+', author_str, re.IGNORECASE):
            parts = re.split(r'\s+and\s+', author_str, flags=re.IGNORECASE)
            for part in parts:
                # Further split by commas if needed
                if ',' in part:
                    subparts = [p.strip() for p in part.split(',') if p.strip()]
                    names.extend(subparts)
                else:
                    names.append(part.strip())
        else:
            # Just split by commas
            if ',' in author_str:
                parts = [p.strip() for p in author_str.split(',') if p.strip()]
                names.extend(parts)
            else:
                names.append(author_str)

        # Clean and normalize each name
        for name in names:
            if should_exclude_author(name):
                continue

            cleaned_name = clean_author_name(name)
            if cleaned_name:
                unique_authors.add(cleaned_name)

    # Sort for easier reading
    sorted_authors = sorted(unique_authors)

    print(f"Total unique authors found: {len(sorted_authors)}")
    print("\nUnique authors:")
    print("-" * 50)

    for i, author in enumerate(sorted_authors, 1):
        print(f"{i:4d}. {author}")

    return unique_authors


def find_potential_duplicates(df, similarity_threshold=0.8):
    """
    Find potential duplicate authors that might be the same person
    with slight variations in their names.

    Parameters:
    df (pandas.DataFrame): The dataframe containing the author column
    similarity_threshold (float): Threshold for considering names similar

    Returns:
    list: List of potential duplicate groups
    """

    # Get unique authors without printing
    authors = df['author'].dropna()
    unique_authors = set()

    for author_entry in authors:
        if pd.isna(author_entry) or author_entry == '':
            continue

        author_str = str(author_entry).strip()

        # Check if this entire entry should be excluded
        if should_exclude_author(author_str):
            continue

        names = []

        if re.search(r'\s+and\s+', author_str, re.IGNORECASE):
            parts = re.split(r'\s+and\s+', author_str, flags=re.IGNORECASE)
            for part in parts:
                if ',' in part:
                    subparts = [p.strip() for p in part.split(',') if p.strip()]
                    names.extend(subparts)
                else:
                    names.append(part.strip())
        else:
            if ',' in author_str:
                parts = [p.strip() for p in author_str.split(',') if p.strip()]
                names.extend(parts)
            else:
                names.append(author_str)

        for name in names:
            if should_exclude_author(name):
                continue

            cleaned_name = clean_author_name(name)
            if cleaned_name:
                unique_authors.add(cleaned_name)

    sorted_authors = sorted(unique_authors)
    potential_duplicates = []

    # Look for names that are substrings of others, but with improved logic
    for i, author1 in enumerate(sorted_authors):
        similar_names = [author1]

        for j, author2 in enumerate(sorted_authors):
            if i != j:
                # More sophisticated similarity check
                # Only consider as potential duplicates if:
                # 1. One name is completely contained in another AND
                # 2. The difference in length is significant (suggesting additional info, not typo)

                author1_lower = author1.lower()
                author2_lower = author2.lower()

                # Special handling for Pierre Klochendle vs Pierre Klochendler
                # Don't consider them duplicates if they're close but different spellings
                if ('pierre klochendle' in [author1_lower, author2_lower] and
                        'pierre klochendler' in [author1_lower, author2_lower]):
                    continue

                # Check if one name is contained in another
                if (author1_lower in author2_lower and len(author2) > len(author1) + 3) or \
                        (author2_lower in author1_lower and len(author1) > len(author2) + 3):
                    if author2 not in similar_names:
                        similar_names.append(author2)

        if len(similar_names) > 1:
            # Sort by length to put the shortest (likely core name) first
            similar_names.sort(key=len)
            if similar_names not in potential_duplicates:
                potential_duplicates.append(similar_names)

    print(f"\n=== POTENTIAL DUPLICATES FOUND ===")
    print("These authors might be the same person:")
    print("-" * 50)

    for i, group in enumerate(potential_duplicates, 1):
        print(f"\nGroup {i}:")
        for name in group:
            print(f"  - {name}")

    return potential_duplicates


import pandas as pd
import re


def normalize_name(name):
    """
    Normalizes a name for comparison by removing extra spaces,
    converting to title case, and handling common variations.
    """
    if not name or pd.isna(name):
        return ""

    # Convert to string and clean
    name = str(name).strip()
    name = re.sub(r'[,\.]+$', '', name)  # Remove trailing commas/periods
    name = re.sub(r'\s+', ' ', name)  # Normalize spaces
    name = name.title()  # Convert to title case

    # Fix common title case issues
    name = re.sub(r'\bMc([a-z])', r'Mc\1'.upper(), name)
    name = re.sub(r'\bO\'([a-z])', lambda m: f"O'{m.group(1).upper()}", name)

    return name


def extract_author_names(author_field):
    """
    Extracts individual author names from a field that might contain
    multiple authors separated by 'and' or commas.
    """
    if not author_field or pd.isna(author_field):
        return []

    author_str = str(author_field).strip()
    names = []

    # Split by 'and' first (case insensitive)
    if re.search(r'\s+and\s+', author_str, re.IGNORECASE):
        parts = re.split(r'\s+and\s+', author_str, flags=re.IGNORECASE)
        for part in parts:
            if ',' in part:
                subparts = [p.strip() for p in part.split(',') if p.strip()]
                names.extend(subparts)
            else:
                names.append(part.strip())
    else:
        # Split by commas
        if ',' in author_str:
            parts = [p.strip() for p in author_str.split(',') if p.strip()]
            names.extend(parts)
        else:
            names.append(author_str)

    # Normalize all names
    normalized_names = []
    for name in names:
        normalized = normalize_name(name)
        if normalized:
            normalized_names.append(normalized)

    return normalized_names


def name_matches(author_names, target_name):
    """
    Checks if any of the author names matches the target name.
    Handles partial matches where the target name might be contained
    in a longer author name (e.g., "Rashid Khalidi" in "Rashid Khalidi, James Smith").
    """
    target_normalized = normalize_name(target_name)

    for author_name in author_names:
        author_normalized = normalize_name(author_name)

        # Exact match
        if author_normalized == target_normalized:
            return True

        # Check if target name is contained in author name
        # This handles cases like "Rashid Khalidi" being found in "Rashid Khalidi, Co-Author"
        if target_normalized in author_normalized:
            return True

        # Check if author name is contained in target name (less likely but possible)
        if author_normalized in target_normalized:
            return True

    return False


def add_voice_column(file_path):
    """
    Adds a 'voice' column to the CSV based on author names.

    Parameters:
    file_path (str): Path to the CSV file

    Returns:
    pandas.DataFrame: DataFrame with the new 'voice' column
    """

    # Gaza-associated authors
    gaza_authors = [
        'Ahmad Tibi',
        'Ali Abunimah',
        'Ayman Odeh',
        'Diana Buttu',
        'Edward W. Said',
        'Faisal Husseini',
        'George Bisharat',
        'Hanan Ashrawi',
        'Hussam Abu Safyia',
        'Marwan Bishara',
        'Mosab Abu Toha',
        'Muhammad Shtayyeh',
        'Mustafa Barghouti',
        'Rashid Khalidi',
        'Saeb Erekat',
        'Yousef Munayyer'
    ]

    # Israel-associated authors
    israel_authors = [
        'Ariel Sharon',
        'Benjamin Netanyahu',
        'Dani Dayan',
        'Danny Danon',
        'Dore Gold',
        'Ehud Barak',
        'Elie Wiesel',
        'Gadi Taub',
        'Isaac Herzog',
        'Michael B. Oren',
        'Naftali Bennett',
        'Ron Prosor',
        'Shimon Peres',
        'Tzipi Livni',
        'Yair Lapid',
        'Yossi Beilin'
    ]

    # Read the CSV file
    df = pd.read_csv(file_path)

    # Initialize the voice column with empty strings
    df['voice'] = ''

    # Track matches for reporting
    gaza_matches = []
    israel_matches = []

    # Process each row
    for index, row in df.iterrows():
        author_field = row['author']

        # Skip if author field is empty
        if pd.isna(author_field) or str(author_field).strip() == '':
            continue

        # Extract individual author names from the field
        author_names = extract_author_names(author_field)

        # Check against Gaza authors
        for gaza_author in gaza_authors:
            if name_matches(author_names, gaza_author):
                df.at[index, 'voice'] = 'gaza'
                gaza_matches.append({
                    'target': gaza_author,
                    'found': author_field,
                    'row': index
                })
                break  # Stop checking once we find a match

        # If not already marked as gaza, check against Israel authors
        if df.at[index, 'voice'] == '':
            for israel_author in israel_authors:
                if name_matches(author_names, israel_author):
                    df.at[index, 'voice'] = 'israel'
                    israel_matches.append({
                        'target': israel_author,
                        'found': author_field,
                        'row': index
                    })
                    break  # Stop checking once we find a match

    # Report results
    print(f"=== VOICE COLUMN RESULTS ===")
    print(f"Total rows processed: {len(df)}")
    print(f"Gaza authors found: {len(gaza_matches)}")
    print(f"Israel authors found: {len(israel_matches)}")
    print(f"Unassigned rows: {len(df[df['voice'] == ''])}")

    print(f"\n=== GAZA AUTHOR MATCHES ===")
    for match in gaza_matches:
        print(f"Row {match['row']}: '{match['target']}' found in '{match['found']}'")

    print(f"\n=== ISRAEL AUTHOR MATCHES ===")
    for match in israel_matches:
        print(f"Row {match['row']}: '{match['target']}' found in '{match['found']}'")

    return df


def save_updated_csv(df, output_path=None):
    """
    Saves the updated DataFrame to a CSV file.

    Parameters:
    df (pandas.DataFrame): The DataFrame to save
    output_path (str): Optional custom output path
    """
    if output_path is None:
        output_path = '/Users/noamkashi/Documents/the_gaza_paper/nyt_opinion_with_voice.csv'

    df.to_csv(output_path, index=False)
    print(f"\nUpdated CSV saved to: {output_path}")


import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np


def plot_voice_distribution_improved(file_path):
    """
    Creates an improved plot showing the distribution of articles by voice over time.
    """

    # Read the data
    df = pd.read_csv(file_path)

    # Filter only rows with 'israel' or 'gaza' voice
    filtered_df = df[df['voice'].isin(['israel', 'gaza'])].copy()

    print(f"Total articles with voice assignment: {len(filtered_df)}")
    print(f"Israeli voice articles: {len(filtered_df[filtered_df['voice'] == 'israel'])}")
    print(f"Gaza/Palestinian voice articles: {len(filtered_df[filtered_df['voice'] == 'gaza'])}")

    # Handle missing month values
    filtered_df['month'] = filtered_df['month'].fillna(1)

    # Create date column - use year-end for annual aggregation like the original
    filtered_df['date'] = pd.to_datetime(filtered_df['year'].astype(str) + '-12-31', errors='coerce')

    # Remove rows with invalid dates
    filtered_df = filtered_df.dropna(subset=['date'])

    # Set date as index
    filtered_df = filtered_df.set_index('date')

    # Count articles per year for each voice (like the original)
    israeli_counts = filtered_df[filtered_df['voice'] == 'israel'].resample('YE').size()
    gaza_counts = filtered_df[filtered_df['voice'] == 'gaza'].resample('YE').size()

    # Combine both series into a single DataFrame
    combined_df = pd.DataFrame({
        'Israeli Voice': israeli_counts,
        'Gaza/Palestinian Voice': gaza_counts
    })

    # Fill missing years with 0
    combined_df = combined_df.fillna(0)

    # Ensure we have data for the full range 1999-2023
    start_year = 1999
    end_year = 2023
    full_range = pd.date_range(start=f'{start_year}-12-31', end=f'{end_year}-12-31', freq='YE')
    combined_df = combined_df.reindex(full_range, fill_value=0)

    # --- Define Key Events ---
    events = {
        "Second Intifada": "2000-09-28",
        "Operation Defensive Shield": "2002-03-29",
        "Withdrawal from Gaza": "2005-08-15",
        "Hamas victory in elections": "2006-01-25",
        "Hamas takeover of Gaza": "2007-06-15",
        "Operation Cast Lead": "2008-12-27",
        "Mavi Marmara Flotilla": "2010-05-31",
        "Operation Pillar of Defense": "2012-11-14",
        "Operation Protective Edge": "2014-07-08",
        "Operation Guardian of the Walls": "2021-05-10",
        "October 7 attacks": "2023-10-07",
    }

    # --- Plotting ---
    plt.style.use('default')
    fig, ax = plt.subplots(figsize=(15, 8))

    # Set background colors to white
    fig.set_facecolor('white')
    ax.set_facecolor('white')

    # Plot the lines with markers like the original
    combined_df.plot(ax=ax, kind='line', linewidth=2, marker='o', markersize=4,
                     color={'Israeli Voice': '#1f77b4', 'Gaza/Palestinian Voice': '#ff7f0e'})

    # --- Add vertical lines for key events with staggered labels ---
    y_positions = [-0.15, -0.25]  # Stagger positions like the original
    y_index = 0

    for event_name, event_date in events.items():
        event_datetime = pd.to_datetime(event_date)
        ax.axvline(event_datetime, color='grey', linestyle='--', linewidth=1.5, alpha=0.7)

        # Use staggered y-positions for labels
        current_y_pos = y_positions[y_index]
        ax.text(event_datetime, current_y_pos, event_name,
                transform=ax.get_xaxis_transform(),
                rotation=60, ha='right', va='top', fontsize=9, color='black')

        y_index = (y_index + 1) % len(y_positions)

    # --- Customize aesthetics like the original ---
    ax.set_title('NYT Opinion Articles: Israeli vs Gaza/Palestinian Voices Over Time (1999-2023)',
                 fontsize=16, fontweight='bold', color='black')
    ax.set_xlabel('Year', fontsize=12, color='black')
    ax.set_ylabel('Number of Articles', fontsize=12, color='black')
    ax.legend(title='Voice', fontsize=10, title_fontsize='11',
              facecolor='white', edgecolor='black')

    # Set x-axis ticks to show every year from 1999 to 2023 (like original)
    years = [pd.Timestamp(f'{year}-12-31') for year in range(start_year, end_year + 1)]
    ax.set_xticks(years)
    ax.set_xticklabels([year.year for year in years], rotation=45, ha='right', color='black')

    # Set tick colors
    ax.tick_params(axis='y', colors='black')
    ax.tick_params(axis='x', colors='black')

    # Add grid like the original
    ax.grid(True, which='both', linestyle='--', linewidth=0.5, alpha=0.6, color='grey')

    # Set y-axis to start from 0 and ensure good visibility of data
    max_val = max(combined_df.max())
    ax.set_ylim(0, max_val * 1.1)

    # Adjust margins like the original
    plt.subplots_adjust(bottom=0.35)

    plt.tight_layout()
    plt.show()

    # Print statistics
    print(f"\n=== STATISTICS ===")
    print(f"Total Israeli voice articles: {int(combined_df['Israeli Voice'].sum())}")
    print(f"Total Gaza/Palestinian voice articles: {int(combined_df['Gaza/Palestinian Voice'].sum())}")

    if combined_df['Israeli Voice'].sum() > 0:
        israeli_peak = combined_df['Israeli Voice'].idxmax()
        print(
            f"Peak year for Israeli voice: {israeli_peak.year} ({int(combined_df.loc[israeli_peak, 'Israeli Voice'])} articles)")

    if combined_df['Gaza/Palestinian Voice'].sum() > 0:
        gaza_peak = combined_df['Gaza/Palestinian Voice'].idxmax()
        print(
            f"Peak year for Gaza/Palestinian voice: {gaza_peak.year} ({int(combined_df.loc[gaza_peak, 'Gaza/Palestinian Voice'])} articles)")

    # Show year-by-year breakdown
    print(f"\n=== YEAR-BY-YEAR BREAKDOWN ===")
    for year in range(start_year, end_year + 1):
        year_date = pd.Timestamp(f'{year}-12-31')
        if year_date in combined_df.index:
            israeli_count = int(combined_df.loc[year_date, 'Israeli Voice'])
            gaza_count = int(combined_df.loc[year_date, 'Gaza/Palestinian Voice'])
            if israeli_count > 0 or gaza_count > 0:
                print(f"{year}: Israeli={israeli_count}, Gaza/Palestinian={gaza_count}")


# Main execution
if __name__ == "__main__":
    file_path = '/Users/noamkashi/Documents/the_gaza_paper/nyt_opinion_with_voice.csv'
    plot_voice_distribution_improved(file_path)
