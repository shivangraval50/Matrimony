import streamlit as st
import pandas as pd
import google.generativeai as genai
from datetime import datetime, timezone
import numpy as np
from pymongo import MongoClient
from bson import ObjectId
import time

# Configure Gemini API
GEMINI_API_KEY = "AIzaSyD9-GthLR2qi-rWYlz9yasIvRL8IN6lw4g"  # Replace with actual API key
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.0-flash-lite')


def get_database():
    """Initialize MongoDB connection"""
    try:
        client = MongoClient("mongodb+srv://saptavidhi:saptavidhi@saptavidhi.lxnk00q.mongodb.net/saptavidhi")
        client.server_info()  # Test connection
        return client['saptavidhi']
    except Exception as e:
        raise Exception(f"Failed to connect to MongoDB: {str(e)}")


def load_data_from_mongodb():
    """Load and process data from MongoDB"""
    db = get_database()
    data = {}

    try:
        # Load profiles
        profiles = list(db.profiles.find())
        profiles_expanded = [{
            'user_id': str(profile['_id']),
            'name': profile.get('user_name', ''),
            'age': int(profile.get('age', 0)),
            'city': profile.get('home_town', ''),
            'state': profile.get('state', ''),
            'education': profile.get('highest_qualification', ''),
            'religion': profile.get('religion', ''),
            'marital_status': profile.get('marital_status', ''),
            'salary': profile.get('salary', ''),
            'contact': profile.get('contact_no', ''),
            'email': profile.get('email', ''),
            'status': profile.get('status', ''),
            'member_type': profile.get('member_type', '')
        } for profile in profiles]
        data['profiles'] = pd.DataFrame(profiles_expanded)

        # Load interactions
        interactions = list(db.conversations.find())
        interactions_expanded = []
        for interaction in interactions:
            if 'participants' in interaction and len(interaction['participants']) >= 2:
                interactions_expanded.append({
                    'interaction_id': str(interaction['_id']),
                    'user_id': str(interaction['participants'][0]),
                    'partner_id': str(interaction['participants'][1]),
                    'messages': [str(msg_id) for msg_id in interaction.get('messages', [])],
                    'created_at': interaction.get('createdAt', None)
                })
        data['interactions'] = pd.DataFrame(interactions_expanded)

        # Load messages
        messages = list(db.messages.find())
        messages_expanded = [{
            'message_id': str(message['_id']),
            'sender_id': str(message.get('senderId', '')),
            'receiver_id': str(message.get('receiverId', '')),
            'message': message.get('message', ''),
            'created_at': message.get('createdAt', None)
        } for message in messages]
        data['messages'] = pd.DataFrame(messages_expanded)

        # Load preferences
        preferences = list(db.preferences.find())
        preferences_expanded = [{
            'user_id': str(pref.get('userdetail_id', '')),
            'age_min': pref.get('min_age', 18),
            'age_max': pref.get('max_age', 60),
            'preferred_marital_status': pref.get('marital_status', []),
            'preferred_religion': pref.get('religion', []),
            'preferred_education': pref.get('highest_qualification', []),
            'preferred_location': pref.get('location', ''),
            'preferred_state': pref.get('state', ''),
            'preferred_country': pref.get('country', ''),
            'preferred_income': pref.get('annual_income', '')
        } for pref in preferences]
        data['preferences'] = pd.DataFrame(preferences_expanded)

        return data
    except Exception as e:
        raise Exception(f"Error loading data from MongoDB: {str(e)}")


def analyze_message_intent(message, retries=3, delay=2):
    """Analyze message intent using Gemini AI with rate limiting and retries"""
    prompt = f"""Analyze the following dating app message and determine if it indicates serious relationship intent 
    or casual/non-serious intent. Consider factors like:
    - Discussion of long-term plans
    - Meaningful personal sharing
    - Genuine questions about compatibility
    - Respectful communication
    vs
    - Superficial small talk
    - Flirty/casual banter
    - Non-committal responses
    - Avoiding serious topics

    Message: "{message}"

    Return only a float score between 0 and 1, where:
    0 = completely casual/non-serious
    1 = very serious relationship intent"""

    for attempt in range(retries):
        try:
            response = model.generate_content(prompt)
            score = float(response.text.strip())
            return min(max(score, 0), 1)
        except Exception as e:
            if attempt < retries - 1:
                st.warning(f"Attempt {attempt + 1} failed. Retrying in {delay} seconds...")
                time.sleep(delay)
            else:
                st.warning(f"Error analyzing message after {retries} attempts: {str(e)}")
                return 0.5


def analyze_preferences(profiles_df, preferences_df, interactions_df):
    """Analyze preference patterns with fixes for data format"""
    interactions_df['mismatches'] = interactions_df.apply(
        lambda row: calculate_preference_mismatch(row, preferences_df, profiles_df),
        axis=1
    )

    # Extract scores and reasons
    interactions_df['mismatch_score'] = interactions_df['mismatches'].apply(lambda x: x['score'])
    interactions_df['mismatch_reasons'] = interactions_df['mismatches'].apply(lambda x: x['reasons'])

    # Group by user_id and calculate statistics
    user_scores = interactions_df.groupby('user_id').agg({
        'mismatch_score': ['mean', 'count'],
        'mismatch_reasons': lambda x: list(set([item for sublist in x for item in sublist]))
    }).reset_index()

    user_scores.columns = ['user_id', 'avg_mismatch', 'interaction_count', 'common_mismatches']
    user_scores = user_scores[user_scores['interaction_count'] >= 1]

    # Get all mismatches and merge with profile data
    all_mismatches = user_scores.merge(
        profiles_df[['user_id', 'name', 'age', 'city', 'state', 'education', 'religion']],
        on='user_id',
        how='left')

    # Calculate attribute mismatches
    attribute_mismatches = analyze_attribute_mismatches(interactions_df, preferences_df, profiles_df)

    return all_mismatches, attribute_mismatches


def analyze_chat_behavior(messages_df, profiles_df, user_id):
    """
    Enhanced chat behavior analysis with serious/non-serious classification
    """
    user_messages = messages_df[
        (messages_df['sender_id'] == user_id) |
        (messages_df['receiver_id'] == user_id)
        ].sort_values('created_at')

    if user_messages.empty:
        return {
            'overall_seriousness': 0.5,
            'conversations': [],
            'message_count': 0,
            'serious_count': 0,
            'non_serious_count': 0,
            'error': 'No messages found for this user'
        }

    conversation_analyses = []
    unique_partners = set(user_messages['receiver_id'].unique()) | set(user_messages['sender_id'].unique())
    unique_partners.discard(user_id)

    serious_count = 0
    non_serious_count = 0
    total_seriousness = 0
    total_conversations = 0

    for partner_id in unique_partners:
        if partner_id not in profiles_df['user_id'].values:
            continue

        conversation_msgs = user_messages[
            ((user_messages['sender_id'] == user_id) & (user_messages['receiver_id'] == partner_id)) |
            ((user_messages['sender_id'] == partner_id) & (user_messages['receiver_id'] == user_id))
            ].sort_values('created_at')

        if len(conversation_msgs) >= 3:
            message_analyses = []
            scores = []

            for _, msg in conversation_msgs.iterrows():
                if pd.notna(msg['message']):
                    score = analyze_message_intent(msg['message'])
                    is_user_message = msg['sender_id'] == user_id

                    message_analyses.append({
                        'timestamp': msg['created_at'],
                        'message': msg['message'],
                        'is_user': is_user_message,
                        'seriousness_score': score if is_user_message else None,
                        'intent_category': 'serious' if score > 0.6 else 'non-serious' if score <= 0.6 else None
                    })

                    if is_user_message:
                        scores.append(score)
                    time.sleep(1)

            if scores:
                avg_score = sum(scores) / len(scores)
                partner_profile = profiles_df[profiles_df['user_id'] == partner_id].iloc[0]

                conversation_analysis = {
                    'partner_id': partner_id,
                    'partner_name': partner_profile.get('name', 'Unknown'),
                    'partner_details': {
                        'age': partner_profile.get('age', 'Unknown'),
                        'city': partner_profile.get('city', 'Unknown'),
                        'education': partner_profile.get('education', 'Unknown'),
                        'religion': partner_profile.get('religion', 'Unknown')
                    },
                    'seriousness_score': avg_score,
                    'status': 'serious' if avg_score > 0.6 else 'non-serious',
                    'message_count': len(conversation_msgs),
                    'messages': message_analyses
                }

                conversation_analyses.append(conversation_analysis)
                total_seriousness += avg_score
                total_conversations += 1

                if avg_score > 0.6:
                    serious_count += 1
                else:
                    non_serious_count += 1

    return {
        'overall_seriousness': total_seriousness / total_conversations if total_conversations > 0 else 0.5,
        'conversations': conversation_analyses,
        'message_count': len(user_messages),
        'serious_count': serious_count,
        'non_serious_count': non_serious_count,
        'error': None
    }


def display_chat_analysis(chat_analysis, selected_name):
    """
    Display enhanced chat analysis with visual indicators and detailed breakdowns
    """
    st.subheader(f"Chat Analysis for {selected_name}")

    # Overall metrics
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Overall Seriousness Score", f"{chat_analysis['overall_seriousness'] * 100:.1f}%")
    with col2:
        st.metric("Serious Conversations", f"{chat_analysis['serious_count']}/10")
    with col3:
        st.metric("Non-serious Conversations", f"{chat_analysis['non_serious_count']}/10")

    # Display conversation analysis
    st.subheader("Detailed Conversation Analysis")

    sorted_conversations = sorted(
        chat_analysis['conversations'],
        key=lambda x: x['seriousness_score'],
        reverse=True
    )

    for convo in sorted_conversations:
        status_color = "🟢" if convo['status'] == 'serious' else "🔴"
        expander_title = (
            f"{status_color} Conversation with {convo['partner_name']} "
            f"(Seriousness: {convo['seriousness_score'] * 100:.1f}%)"
        )

        with st.expander(expander_title):
            # Partner details
            st.markdown("**Partner Details:**")
            details = convo['partner_details']
            st.write(f"Age: {details['age']}")
            st.write(f"Location: {details['city']}")
            st.write(f"Education: {details['education']}")
            st.write(f"Religion: {details['religion']}")

            # Message analysis
            st.markdown("**Conversation Analysis:**")
            for msg in convo['messages']:
                if msg['is_user']:
                    score_indicator = "🟢" if msg.get('intent_category') == 'serious' else "🔴"
                    score_display = f" ({msg['seriousness_score'] * 100:.1f}%)"
                else:
                    score_indicator = "👤"
                    score_display = ""

                message_text = (
                    f"{msg['timestamp']} {score_indicator} "
                    f"{'🙋‍♂️ You' if msg['is_user'] else '👤 Partner'}{score_display}: {msg['message']}"
                )

                if msg['is_user'] and msg.get('intent_category') == 'serious':
                    st.markdown(f"<div style='background-color: #e6ffe6; padding: 5px;'>{message_text}</div>",
                                unsafe_allow_html=True)
                elif msg['is_user'] and msg.get('intent_category') == 'non-serious':
                    st.markdown(f"<div style='background-color: #ffe6e6; padding: 5px;'>{message_text}</div>",
                                unsafe_allow_html=True)
                else:
                    st.write(message_text)


def get_paginated_users(top_mismatches, page_number, users_per_page=10):
    """Get a paginated subset of users"""
    start_idx = page_number * users_per_page
    end_idx = start_idx + users_per_page
    return top_mismatches.iloc[start_idx:end_idx]


def calculate_preference_mismatch(row, preferences_df, profiles_df):
    """Calculate preference mismatch score and reasons"""
    user_prefs = preferences_df[preferences_df['user_id'] == row['user_id']]
    partner_profile = profiles_df[profiles_df['user_id'] == row['partner_id']]

    mismatches = {
        'score': 0,
        'reasons': []
    }

    if user_prefs.empty or partner_profile.empty:
        return mismatches

    user_prefs = user_prefs.iloc[0]
    partner_profile = partner_profile.iloc[0]

    # Check age mismatch
    partner_age = int(partner_profile['age']) if pd.notna(partner_profile['age']) else 0
    if not (user_prefs['age_min'] <= partner_age <= user_prefs['age_max']):
        mismatches['score'] += 1
        mismatches['reasons'].append(
            f"Age preference: {user_prefs['age_min']}-{user_prefs['age_max']}, Partner: {partner_age}"
        )

    # Check location mismatch
    if partner_profile['state'] != user_prefs['preferred_state']:
        mismatches['score'] += 1
        mismatches['reasons'].append(
            f"Location preference: {user_prefs['preferred_state']}, Partner: {partner_profile['state']}"
        )

    # Check education mismatch
    if partner_profile['education'] not in user_prefs['preferred_education']:
        mismatches['score'] += 1
        mismatches['reasons'].append(
            f"Education preference: {user_prefs['preferred_education']}, Partner: {partner_profile['education']}"
        )

    # Check religion mismatch
    if partner_profile['religion'] not in user_prefs['preferred_religion']:
        mismatches['score'] += 1
        mismatches['reasons'].append(
            f"Religion preference: {user_prefs['preferred_religion']}, Partner: {partner_profile['religion']}"
        )

    return mismatches

def analyze_attribute_mismatches(interactions_df, preferences_df, profiles_df):
    """Analyze which attributes are most commonly mismatched"""
    attribute_mismatches = {
        'age': 0,
        'location': 0,
        'education': 0,
        'religion': 0
    }

    total_interactions = len(interactions_df)
    if total_interactions == 0:
        return attribute_mismatches

    for _, interaction in interactions_df.iterrows():
        user_prefs = preferences_df[preferences_df['user_id'] == interaction['user_id']]
        partner_profile = profiles_df[profiles_df['user_id'] == interaction['partner_id']]

        if user_prefs.empty or partner_profile.empty:
            continue

        user_prefs = user_prefs.iloc[0]
        partner_profile = partner_profile.iloc[0]

        # Check age mismatch
        partner_age = int(partner_profile['age']) if pd.notna(partner_profile['age']) else 0
        if not (user_prefs['age_min'] <= partner_age <= user_prefs['age_max']):
            attribute_mismatches['age'] += 1

        # Check location mismatch
        if partner_profile['state'] != user_prefs['preferred_state']:
            attribute_mismatches['location'] += 1

        # Check education mismatch
        if partner_profile['education'] not in user_prefs['preferred_education']:
            attribute_mismatches['education'] += 1

        # Check religion mismatch
        if partner_profile['religion'] not in user_prefs['preferred_religion']:
            attribute_mismatches['religion'] += 1

    # Convert to percentages
    for attr in attribute_mismatches:
        attribute_mismatches[attr] = (attribute_mismatches[attr] / total_interactions) * 100

    return attribute_mismatches

def main():
    st.title("Indian Dating Platform Analysis")

    try:
        # Load data
        with st.spinner("Loading data from MongoDB..."):
            dfs = load_data_from_mongodb()

        # Display summary
        st.subheader("Dataset Summary")
        st.write(f"Number of users: {len(dfs['profiles'])}")
        st.write(f"Number of interactions: {len(dfs['interactions'])}")
        st.write(f"Number of messages: {len(dfs['messages'])}")

        # Initialize session state for pagination
        if 'page_number' not in st.session_state:
            st.session_state.page_number = 0

        # Preference Analysis
        st.header("Preference Analysis")
        if st.button("Analyze Preference Mismatches"):
            with st.spinner("Analyzing preference patterns..."):
                try:
                    top_mismatches, attribute_mismatches = analyze_preferences(
                        dfs['profiles'],
                        dfs['preferences'],
                        dfs['interactions']
                    )

                    # Store results in session state
                    st.session_state.top_mismatches = top_mismatches
                    st.session_state.dfs = dfs
                    st.session_state.total_pages = len(top_mismatches) // 10

                    # Display mismatches
                    st.subheader("Most Ignored Attributes in Partner Selection")
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("Age Mismatch", f"{attribute_mismatches['age']:.1f}%")
                    with col2:
                        st.metric("Location Mismatch", f"{attribute_mismatches['location']:.1f}%")
                    with col3:
                        st.metric("Education Mismatch", f"{attribute_mismatches['education']:.1f}%")
                    with col4:
                        st.metric("Religion Mismatch", f"{attribute_mismatches['religion']:.1f}%")

                    st.success("Analysis complete!")

                except Exception as e:
                    st.error(f"Analysis error: {str(e)}")
                    st.write("Please check your data format and try again.")

        # Pagination Controls
        if 'top_mismatches' in st.session_state:
            col1, col2, col3 = st.columns([1, 2, 1])

            with col1:
                if st.button("← Previous 10 Users",
                           disabled=st.session_state.page_number <= 0):
                    st.session_state.page_number -= 1
                    st.rerun()

            with col2:
                st.write(f"Page {st.session_state.page_number + 1} of {st.session_state.total_pages + 1}")

            with col3:
                if st.button("Next 10 Users →",
                           disabled=st.session_state.page_number >= st.session_state.total_pages):
                    st.session_state.page_number += 1
                    st.rerun()

            # Get current page of users
            current_users = get_paginated_users(st.session_state.top_mismatches,
                                             st.session_state.page_number)

            # Show user analysis for current page
            st.subheader(f"Users {st.session_state.page_number * 10 + 1} - {st.session_state.page_number * 10 + len(current_users)}")
            for _, row in current_users.iterrows():
                if pd.notna(row['name']):
                    with st.expander(f"User {row['name']} (Avg Mismatch Score: {row['avg_mismatch']:.2f})"):
                        st.write("**Profile Details:**")
                        st.write(f"- Age: {row['age']}")
                        st.write(f"- Location: {row['city']}, {row['state']}")
                        st.write(f"- Education: {row['education']}")
                        st.write(f"- Religion: {row['religion']}")
                        st.write("\n**Common Mismatches:**")
                        for mismatch in row['common_mismatches']:
                            st.write(f"- {mismatch}")
                        st.write(f"\nTotal Interactions: {row['interaction_count']}")

            # Chat Analysis Section
            st.header("Chat Analysis")

            # Create user options from current page
            user_options = []
            for _, row in current_users.iterrows():
                if pd.notna(row['name']) and pd.notna(row['city']):
                    name = str(row['name'])
                    city = str(row['city'])
                    user_options.append(f"{name} ({city})")

            if user_options:
                selected_option = st.selectbox(
                    "Select a user to analyze chat behavior:",
                    user_options,
                    key=f"user_select_{st.session_state.page_number}"  # Unique key for each page
                )

                if st.button("Analyze Chat Behavior"):
                    with st.spinner("Analyzing chat patterns (this may take a while due to rate limits)..."):
                        try:
                            # Extract name from selected option
                            selected_name = selected_option.split(' (')[0]
                            selected_user = current_users[
                                current_users['name'] == selected_name
                            ]['user_id'].iloc[0]

                            chat_analysis = analyze_chat_behavior(
                                st.session_state.dfs['messages'],
                                st.session_state.dfs['profiles'],
                                selected_user
                            )

                            if chat_analysis['error']:
                                st.warning(chat_analysis['error'])
                            else:
                                display_chat_analysis(chat_analysis, selected_name)

                        except Exception as e:
                            st.error(f"Error analyzing chat behavior: {str(e)}")
                            st.write("Please try again with a different user or check the data.")
            else:
                st.warning("No users available for analysis on this page.")

    except Exception as e:
        st.error(f"Failed to connect to MongoDB: {str(e)}")
        st.write("Please check your MongoDB connection settings and try again.")

if __name__ == "__main__":
    main()