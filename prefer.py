import streamlit as st
import pandas as pd
import google.generativeai as genai
from datetime import datetime
import json
from collections import defaultdict
import time
from tqdm import tqdm

# Configure Gemini API with hardcoded key
GEMINI_API_KEY = "api"  # Replace with your actual API key
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-pro')


def calculate_mismatch_score(user_preferences, interaction):
    """Calculate mismatch score for a single interaction"""
    score = 0

    # Age mismatch
    if not (user_preferences['age_min'] <= interaction['partner_age'] <= user_preferences['age_max']):
        score += 1

    # Location mismatch
    if interaction['partner_city'] != user_preferences['city_preference']:
        score += 1

    # Education mismatch
    edu_levels = {"Bachelor's": 1, "Master's": 2, "PhD": 3}
    if edu_levels.get(interaction['partner_education'], 0) < edu_levels.get(user_preferences['education_min'], 0):
        score += 1

    return score


def analyze_preferences_without_llm(user_data, preferences, interactions):
    """Analyze preferences without using LLM to avoid API quota issues"""
    total_interactions = len(interactions)
    if total_interactions == 0:
        return {
            "match_percentage": "0",
            "ignored_preferences": ["No interactions found"],
            "mismatch_patterns": "No data available",
            "outside_preference_frequency": "0%"
        }

    # Calculate mismatches
    mismatch_counts = defaultdict(int)
    total_mismatches = 0

    for interaction in interactions:
        # Check age preference
        if not (preferences['age_min'] <= interaction['partner_age'] <= preferences['age_max']):
            mismatch_counts['age'] += 1
            total_mismatches += 1

        # Check location preference
        if interaction['partner_city'] != preferences['city_preference']:
            mismatch_counts['location'] += 1
            total_mismatches += 1

        # Check education preference
        edu_levels = {"Bachelor's": 1, "Master's": 2, "PhD": 3}
        if edu_levels.get(interaction['partner_education'], 0) < edu_levels.get(preferences['education_min'], 0):
            mismatch_counts['education'] += 1
            total_mismatches += 1

    # Calculate percentages
    match_percentage = 100 - (total_mismatches / (total_interactions * 3) * 100)

    # Get commonly ignored preferences
    ignored_preferences = [
        f"{pref} ({count} times)"
        for pref, count in mismatch_counts.items()
        if count > 0
    ]

    # Generate mismatch patterns description
    patterns = []
    for pref, count in mismatch_counts.items():
        percentage = (count / total_interactions) * 100
        if percentage > 20:  # Only include significant patterns
            patterns.append(f"{pref} preferences ignored in {percentage:.1f}% of interactions")

    mismatch_patterns = "; ".join(patterns) if patterns else "No significant mismatch patterns found"

    return {
        "match_percentage": f"{match_percentage:.1f}",
        "ignored_preferences": ignored_preferences,
        "mismatch_patterns": mismatch_patterns,
        "outside_preference_frequency": f"{(total_mismatches / (total_interactions * 3) * 100):.1f}%"
    }


def analyze_all_users(profiles_df, preferences_df, interactions_df):
    """Analyze all users using local calculations instead of LLM"""
    user_scores = []
    progress_bar = st.progress(0)
    status_text = st.empty()

    # Group interactions by user_id
    interactions_by_user = interactions_df.groupby('user_id')
    total_users = len(profiles_df['user_id'].unique())

    for idx, user_id in enumerate(profiles_df['user_id'].unique(), 1):
        status_text.text(f"Analyzing user {idx}/{total_users}: {user_id}")
        progress_bar.progress(idx / total_users)

        try:
            user_profile = profiles_df[profiles_df['user_id'] == user_id].iloc[0].to_dict()
            user_preferences = preferences_df[preferences_df['user_id'] == user_id].iloc[0].to_dict()
            user_interactions = interactions_by_user.get_group(user_id).to_dict('records')

            # Calculate total mismatch score
            total_score = sum(
                calculate_mismatch_score(user_preferences, interaction)
                for interaction in user_interactions
            )
            mismatch_score = (total_score / (len(user_interactions) * 3)) * 100

            # Get detailed analysis without using LLM
            analysis = analyze_preferences_without_llm(
                user_profile,
                user_preferences,
                user_interactions
            )

            user_scores.append({
                'user_id': user_id,
                'profile': user_profile,
                'preferences': user_preferences,
                'mismatch_score': mismatch_score,
                'analysis': analysis
            })

        except Exception as e:
            st.error(f"Error analyzing user {user_id}: {str(e)}")
            continue

    progress_bar.empty()
    status_text.empty()

    # Sort by mismatch score and get top 10
    return sorted(user_scores, key=lambda x: x['mismatch_score'], reverse=True)[:10]


def main():
    st.title("Indian Dating Preferences Analysis Tool")

    uploaded_files = st.file_uploader(
        "Upload your Excel files (profile.xlsx, preferences.xlsx, interactions.xlsx)",
        type=['xlsx'],
        accept_multiple_files=True
    )

    if uploaded_files and len(uploaded_files) == 3:
        try:
            # Load data
            dfs = {}
            for file in uploaded_files:
                if 'profile' in file.name.lower():
                    dfs['profiles'] = pd.read_excel(file)
                elif 'preference' in file.name.lower():
                    dfs['preferences'] = pd.read_excel(file)
                elif 'interaction' in file.name.lower():
                    dfs['interactions'] = pd.read_excel(file)

            if len(dfs) == 3:
                if st.button("Analyze All Users"):
                    with st.spinner("Analyzing dating patterns for all users..."):
                        top_users = analyze_all_users(
                            dfs['profiles'],
                            dfs['preferences'],
                            dfs['interactions']
                        )

                        # Display results for top 10 users
                        st.subheader("Top 10 Users with Highest Out-of-Preference Matches")

                        for idx, user_data in enumerate(top_users, 1):
                            with st.expander(
                                    f"#{idx} - User {user_data['user_id']} (Mismatch Score: {user_data['mismatch_score']:.1f}%)"):
                                col1, col2 = st.columns(2)

                                with col1:
                                    st.subheader("User Profile")
                                    st.json(user_data['profile'])

                                    st.subheader("Preferences")
                                    st.json(user_data['preferences'])

                                with col2:
                                    st.metric(
                                        "Match Rate",
                                        user_data['analysis']['match_percentage'] + "%"
                                    )

                                    st.subheader("Commonly Ignored Preferences")
                                    for pref in user_data['analysis']['ignored_preferences']:
                                        st.write(f"- {pref}")

                                    st.subheader("Mismatch Patterns")
                                    st.write(user_data['analysis']['mismatch_patterns'])

                                    st.metric(
                                        "Out of Preference Frequency",
                                        user_data['analysis']['outside_preference_frequency']
                                    )
            else:
                st.error("Please ensure you upload all three required Excel files")

        except Exception as e:
            st.error(f"Error processing files: {str(e)}")
            st.write("Please ensure your Excel files have the correct format")
    else:
        st.info("Please upload all three Excel files: profile.xlsx, preferences.xlsx, and interactions.xlsx")


if __name__ == "__main__":
    main()