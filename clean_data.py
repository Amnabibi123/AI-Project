import pandas as pd
import numpy as np

# --- File Names ---
DATA_FILE_ORIGINAL = "StudyFocus_Merged_Dataset.csv"
DATA_FILE_CLEANED = "StudyFocus_Merged_Dataset_Cleaned.csv"

# --- 1. Load the dataset (Purani file ko load karna) ---
try:
    df = pd.read_csv(DATA_FILE_ORIGINAL)
    print(f"Successfully loaded '{DATA_FILE_ORIGINAL}'.")
except FileNotFoundError:
    print(f"Error: Original file '{DATA_FILE_ORIGINAL}' not found. Please ensure the file is in the current directory.")
    exit()

# --- 2. Imputation Strategy (Gaps ko bharne ka tareeqa) ---
# Har column mein check karega ki woh number hai ya text
for column in df.columns:
    if pd.api.types.is_numeric_dtype(df[column]):
        # Strategy for Numbers (Numeric Columns): Fill with the Mean (Average)
        if df[column].isnull().all():
            # Agar poora column khali ho, toh 0 se fill karein
            df[column] = df[column].fillna(0)
        else:
            # Agar kuch cells khali hon, toh average se fill karein
            df[column] = df[column].fillna(df[column].mean())
            
    elif df[column].dtype == 'object':
        # Strategy for Categories (Text Columns): Fill with the Mode (Most Frequent Value)
        mode_value = df[column].mode()
        if not mode_value.empty:
            # Most frequently aane wali value se fill karein
            df[column] = df[column].fillna(mode_value[0])
        else:
            # Agar mode na milay, toh 'N/A' se fill karein
            df[column] = df[column].fillna('N/A')

# --- 3. Save the Cleaned File (Nayi file save karna) ---
df.to_csv(DATA_FILE_CLEANED, index=False)
print(f"\n✅ All missing cells resolved.")
print(f"Cleaned dataset saved as '{DATA_FILE_CLEANED}'.")
print("\n--- Next Step ---")
print(f"Ab apni main AI file mein 'DATA_FILE = \"{DATA_FILE_CLEANED}\"' set karein.")