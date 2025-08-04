import pandas as pd
import re


def normalize_contributor_name(name):
    """
    Normalizes a contributor name for comparison.

    Parameters:
    name (str): The contributor name to clean

    Returns:
    str: Cleaned and normalized name, or None if invalid
    """

    if not name or pd.isna(name):
        return None

    # Convert to string and strip whitespace
    name = str(name).strip()

    # Remove trailing commas, periods, and semicolons
    name = re.sub(r'[,\.;]+$', '', name)

    # Remove extra whitespace
    name = re.sub(r'\s+', ' ', name).strip()

    # Skip if empty after cleaning
    if not name:
        return None

    # Normalize case - convert to title case for consistency
    name = name.title()

    # Fix common title case issues
    name = re.sub(r'\bMc([a-z])', r'Mc\1'.upper(), name)
    name = re.sub(r'\bO\'([a-z])', lambda m: f"O'{m.group(1).upper()}", name)

    return name


def clean_and_print_contributors(df):
    """
    Cleans the tags_contributor column by removing empty rows and
    prints unique contributor names.

    Parameters:
    df (pandas.DataFrame): The dataframe to clean

    Returns:
    tuple: (cleaned_df, unique_contributors_set)
    """

    print(f"Original rows: {len(df)}")

    # Remove rows where tags_contributor is empty, null, or contains only whitespace
    df_cleaned = df[df['tags_contributor'].notna()]  # Remove null values
    df_cleaned = df_cleaned[df_cleaned['tags_contributor'].str.len() > 0]  # Remove empty strings
    df_cleaned = df_cleaned[df_cleaned['tags_contributor'].str.strip().str.len() > 0]  # Remove whitespace-only

    print(f"Rows after removing empty contributors: {len(df_cleaned)}")
    print(f"Removed {len(df) - len(df_cleaned)} rows")

    # Set to store unique contributor names
    unique_contributors = set()

    # Process each contributor entry
    for contributor_entry in df_cleaned['tags_contributor']:
        if pd.isna(contributor_entry) or str(contributor_entry).strip() == '':
            continue

        contributor_str = str(contributor_entry).strip()

        # Split by semicolons (main separator in Guardian data)
        names = []
        if ';' in contributor_str:
            parts = contributor_str.split(';')
            for part in parts:
                cleaned_part = part.strip()
                if cleaned_part:
                    names.append(cleaned_part)
        else:
            names.append(contributor_str)

        # Clean and normalize each name
        for name in names:
            cleaned_name = normalize_contributor_name(name)
            if cleaned_name:
                unique_contributors.add(cleaned_name)

    # Sort for easier reading
    sorted_contributors = sorted(unique_contributors)

    print(f"\nTotal unique contributors found: {len(sorted_contributors)}")
    print("\nUnique contributors:")
    print("-" * 60)

    for i, contributor in enumerate(sorted_contributors, 1):
        print(f"{i:4d}. {contributor}")

    return df_cleaned, unique_contributors


def analyze_multi_author_entries(df):
    """
    Analyzes entries with multiple authors.

    Parameters:
    df (pandas.DataFrame): The dataframe to analyze

    Returns:
    dict: Analysis results
    """

    single_author_count = 0
    multi_author_count = 0
    multi_author_examples = []

    for contributor_entry in df['tags_contributor']:
        if pd.isna(contributor_entry):
            continue

        contributor_str = str(contributor_entry).strip()

        if ';' in contributor_str:
            multi_author_count += 1
            multi_author_examples.append(contributor_str)
        else:
            single_author_count += 1

    print(f"\n=== MULTI-AUTHOR ANALYSIS ===")
    print(f"Single author articles: {single_author_count}")
    print(f"Multi-author articles: {multi_author_count}")
    print(
        f"Percentage of multi-author articles: {multi_author_count / (single_author_count + multi_author_count) * 100:.1f}%")

    print(f"\nExamples of multi-author entries:")
    for i, example in enumerate(multi_author_examples[:10], 1):
        print(f"{i:2d}. {example}")

    if len(multi_author_examples) > 10:
        print(f"... and {len(multi_author_examples) - 10} more")

    return {
        'single_author_count': single_author_count,
        'multi_author_count': multi_author_count,
        'multi_author_examples': multi_author_examples
    }


def save_cleaned_guardian_csv(df, output_path=None):
    """
    Saves the cleaned DataFrame to a CSV file.

    Parameters:
    df (pandas.DataFrame): The DataFrame to save
    output_path (str): Optional custom output path
    """
    if output_path is None:
        output_path = '/Users/noamkashi/Documents/the_gaza_paper/guardian_opinion_cleaned.csv'

    df.to_csv(output_path, index=False)
    print(f"\nCleaned CSV saved to: {output_path}")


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
    name = re.sub(r'[,\.;]+$', '', name)  # Remove trailing commas/periods/semicolons
    name = re.sub(r'\s+', ' ', name)  # Normalize spaces
    name = name.title()  # Convert to title case

    # Fix common title case issues
    name = re.sub(r'\bMc([a-z])', r'Mc\1'.upper(), name)
    name = re.sub(r'\bO\'([a-z])', lambda m: f"O'{m.group(1).upper()}", name)

    return name


def extract_contributor_names(contributor_field):
    """
    Extracts individual contributor names from a field that might contain
    multiple contributors separated by semicolons.
    """
    if not contributor_field or pd.isna(contributor_field):
        return []

    contributor_str = str(contributor_field).strip()
    names = []

    # Split by semicolons (Guardian's format)
    if ';' in contributor_str:
        parts = contributor_str.split(';')
        for part in parts:
            cleaned_part = part.strip()
            if cleaned_part:
                names.append(cleaned_part)
    else:
        names.append(contributor_str)

    # Normalize all names
    normalized_names = []
    for name in names:
        normalized = normalize_name(name)
        if normalized:
            normalized_names.append(normalized)

    return normalized_names


def name_matches(contributor_names, target_name):
    """
    Checks if any of the contributor names matches the target name.
    Handles partial matches where the target name might be contained
    in a longer contributor name.
    """
    target_normalized = normalize_name(target_name)

    for contributor_name in contributor_names:
        contributor_normalized = normalize_name(contributor_name)

        # Exact match
        if contributor_normalized == target_normalized:
            return True

        # Check if target name is contained in contributor name
        # This handles cases like "Rashid Khalidi" being found in "Rashid Khalidi, Professor"
        if target_normalized in contributor_normalized:
            return True

        # Check if contributor name is contained in target name (less likely but possible)
        if contributor_normalized in target_normalized:
            return True

    return False


def add_voice_column_guardian(file_path):
    """
    Adds a 'voice' column to the Guardian CSV based on contributor names.

    Parameters:
    file_path (str): Path to the CSV file

    Returns:
    pandas.DataFrame: DataFrame with the new 'voice' column
    """

    # Gaza-associated contributors
    gaza_contributors = [
        'Aida Touma-Sliman',
        'Ali Abunimah',
        'Basim Naim',
        'Hanan Ashrawi',
        'Haneen Zoabi',
        'Ibrahim Kalin',
        'Ismail Haniyeh',
        'Joseph Massad',
        'Khalid Mish\'al',
        'Mahmoud Abbas',
        'Manuel Hassassian',
        'Mona Eltahawy',
        'Mustafa Barghouti',
        'Nadim Sirhan',
        'Nimer Sultany',
        'Omar Barghouti',
        'Owen Jones',
        'Raja Shehadeh',
        'Rashid Khalidi',
        'Saeb Erekat',
        'Saree Makdisi',
        'Wadah Khanfar'
    ]

    # Israel-associated contributors
    israel_contributors = [
        'Daniel Taub',
        'Danny Ayalon',
        'Gilad Erdan',
        'Maajid Nawaz',
        'Margaret Hodge',
        'Michael Herzog',
        'Ron Prosor',
        'Shimon Peres',
        'Shlomo Ben-Ami',
        'Tzipi Livni',
        'Uri Dromi',
        'Yair Lapid'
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
        contributor_field = row['tags_contributor']

        # Skip if contributor field is empty
        if pd.isna(contributor_field) or str(contributor_field).strip() == '':
            continue

        # Extract individual contributor names from the field
        contributor_names = extract_contributor_names(contributor_field)

        # Check against Gaza contributors
        for gaza_contributor in gaza_contributors:
            if name_matches(contributor_names, gaza_contributor):
                df.at[index, 'voice'] = 'gaza'
                gaza_matches.append({
                    'target': gaza_contributor,
                    'found': contributor_field,
                    'row': index
                })
                break  # Stop checking once we find a match

        # If not already marked as gaza, check against Israel contributors
        if df.at[index, 'voice'] == '':
            for israel_contributor in israel_contributors:
                if name_matches(contributor_names, israel_contributor):
                    df.at[index, 'voice'] = 'israel'
                    israel_matches.append({
                        'target': israel_contributor,
                        'found': contributor_field,
                        'row': index
                    })
                    break  # Stop checking once we find a match

    # Report results
    print(f"=== GUARDIAN VOICE COLUMN RESULTS ===")
    print(f"Total rows processed: {len(df)}")
    print(f"Gaza contributors found: {len(gaza_matches)}")
    print(f"Israel contributors found: {len(israel_matches)}")
    print(f"Unassigned rows: {len(df[df['voice'] == ''])}")

    print(f"\n=== GAZA CONTRIBUTOR MATCHES ===")
    for match in gaza_matches:
        print(f"Row {match['row']}: '{match['target']}' found in '{match['found']}'")

    print(f"\n=== ISRAEL CONTRIBUTOR MATCHES ===")
    for match in israel_matches:
        print(f"Row {match['row']}: '{match['target']}' found in '{match['found']}'")

    return df


def save_guardian_with_voice(df, output_path=None):
    """
    Saves the updated DataFrame to a CSV file.

    Parameters:
    df (pandas.DataFrame): The DataFrame to save
    output_path (str): Optional custom output path
    """
    if output_path is None:
        output_path = '/Users/noamkashi/Documents/the_gaza_paper/guardian_opinion_with_voice.csv'

    df.to_csv(output_path, index=False)
    print(f"\nUpdated Guardian CSV saved to: {output_path}")


import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np


def plot_guardian_voice_distribution(file_path):
    """
    Creates a plot showing the distribution of Guardian opinion articles by voice
    (Israeli vs Gaza/Palestinian) over time.

    Parameters:
    file_path (str): Path to the CSV file with the voice column
    """

    # Read the data
    df = pd.read_csv(file_path)

    # Filter only rows with 'israel' or 'gaza' voice
    filtered_df = df[df['voice'].isin(['israel', 'gaza'])].copy()

    print(f"Total Guardian articles with voice assignment: {len(filtered_df)}")
    print(f"Israeli voice articles: {len(filtered_df[filtered_df['voice'] == 'israel'])}")
    print(f"Gaza/Palestinian voice articles: {len(filtered_df[filtered_df['voice'] == 'gaza'])}")

    # Convert web_publication_date to datetime
    filtered_df['web_publication_date'] = pd.to_datetime(filtered_df['web_publication_date'], errors='coerce')

    # Remove rows with invalid dates
    filtered_df = filtered_df.dropna(subset=['web_publication_date'])

    print(f"Articles after date processing: {len(filtered_df)}")
    print(f"Date range: {filtered_df['web_publication_date'].min()} to {filtered_df['web_publication_date'].max()}")

    # Extract year from publication date for annual aggregation
    filtered_df['year'] = filtered_df['web_publication_date'].dt.year
    filtered_df['date'] = pd.to_datetime(filtered_df['year'].astype(str) + '-12-31', errors='coerce')

    # Set date as index
    filtered_df = filtered_df.set_index('date')

    # Count articles per year for each voice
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
    ax.set_title('Guardian Opinion Articles: Israeli vs Gaza/Palestinian Voices Over Time (1999-2023)',
                 fontsize=16, fontweight='bold', color='black')
    ax.set_xlabel('Year', fontsize=12, color='black')
    ax.set_ylabel('Number of Articles', fontsize=12, color='black')
    ax.legend(title='Voice', fontsize=10, title_fontsize='11',
              facecolor='white', edgecolor='black')

    # Set x-axis ticks to show every year from 1999 to 2023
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
    if max_val > 0:
        ax.set_ylim(0, max_val * 1.1)
    else:
        ax.set_ylim(0, 1)

    # Adjust margins like the original
    plt.subplots_adjust(bottom=0.35)

    plt.tight_layout()
    plt.show()

    # Print statistics
    print(f"\n=== GUARDIAN STATISTICS ===")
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
    file_path = '/Users/noamkashi/Documents/the_gaza_paper/guardian_opinion_with_voice.csv'
    plot_guardian_voice_distribution(file_path)