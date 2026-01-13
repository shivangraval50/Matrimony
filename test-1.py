import streamlit as st
import pandas as pd
import google.generativeai as genai
from datetime import datetime, timezone
import numpy as np
from pymongo import MongoClient
from bson import ObjectId
import time  # For rate limiting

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

    # Fix column names
    user_scores.columns = ['user_id', 'avg_mismatch', 'interaction_count', 'common_mismatches']

    # Filter users with sufficient interactions
    user_scores = user_scores[user_scores['interaction_count'] >= 1]  # Adjusted threshold

    # Get top mismatches and merge with profile data
    top_mismatches = user_scores.nlargest(10, 'avg_mismatch')
    top_mismatches = top_mismatches.merge(
        profiles_df[['user_id', 'name', 'age', 'city', 'state', 'education', 'religion']],
        on='user_id',
        how='left')

    # Calculate attribute mismatches
    total_interactions = len(interactions_df)
    attribute_mismatches = {
        'age': sum(interactions_df['mismatches'].apply(
            lambda x: 'Age preference' in str(x['reasons']))) / total_interactions * 100,
        'location': sum(interactions_df['mismatches'].apply(
            lambda x: 'Location preference' in str(x['reasons']))) / total_interactions * 100,
        'education': sum(interactions_df['mismatches'].apply(
            lambda x: 'Education preference' in str(x['reasons']))) / total_interactions * 100,
        'religion': sum(interactions_df['mismatches'].apply(
            lambda x: 'Religion preference' in str(x['reasons']))) / total_interactions * 100
    }

    return top_mismatches, attribute_mismatches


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
            if attempt < retries - 1:  # Not the last attempt
                st.warning(f"Attempt {attempt + 1} failed. Retrying in {delay} seconds...")
                time.sleep(delay)  # Add delay before retrying
            else:
                st.warning(f"Error analyzing message after {retries} attempts: {str(e)}")
                return 0.5  # Fallback value if all retries fail



def analyze_chat_behavior(messages_df, profiles_df, user_id):
    """
    Analyze user chat behavior with improved error handling and profile validation

    Args:
        messages_df (pd.DataFrame): Messages dataframe
        profiles_df (pd.DataFrame): Profiles dataframe
        user_id (str): ID of the user to analyze

    Returns:
        dict: Analysis results including overall seriousness and conversation details
    """
    # Filter messages for the user
    user_messages = messages_df[
        (messages_df['sender_id'] == user_id) |
        (messages_df['receiver_id'] == user_id)
        ].sort_values('created_at')

    if user_messages.empty:
        return {
            'overall_seriousness': 0.5,
            'top_casual_conversations': [],
            'message_count': 0,
            'error': 'No messages found for this user'
        }

    # Analyze sent messages
    message_scores = []
    sent_messages = user_messages[user_messages['sender_id'] == user_id]
    for _, msg in sent_messages.iterrows():
        if pd.notna(msg['message']):  # Check if message is not null
            score = analyze_message_intent(msg['message'])
            message_scores.append(score)
            time.sleep(1)  # Rate limiting

    overall_seriousness = sum(message_scores) / len(message_scores) if message_scores else 0.5

    # Analyze conversations with different partners
    conversation_scores = []
    unique_partners = set(user_messages['receiver_id'].unique()) | set(user_messages['sender_id'].unique())
    unique_partners.discard(user_id)

    for partner_id in unique_partners:
        # Verify partner exists in profiles
        if partner_id not in profiles_df['user_id'].values:
            continue

        # Get conversation messages
        conversation_msgs = user_messages[
            ((user_messages['sender_id'] == user_id) & (user_messages['receiver_id'] == partner_id)) |
            ((user_messages['sender_id'] == partner_id) & (user_messages['receiver_id'] == user_id))
            ].sort_values('created_at')

        if len(conversation_msgs) >= 3:  # Reduced minimum message threshold
            scores = []
            for _, msg in conversation_msgs[conversation_msgs['sender_id'] == user_id].iterrows():
                if pd.notna(msg['message']):
                    score = analyze_message_intent(msg['message'])
                    scores.append(score)
                    time.sleep(1)

            if scores:  # Only add if we have scores
                avg_score = sum(scores) / len(scores)
                partner_profile = profiles_df[profiles_df['user_id'] == partner_id].iloc[0]
                conversation_scores.append({
                    'partner_id': partner_id,
                    'partner_name': partner_profile.get('name', 'Unknown'),
                    'seriousness_score': avg_score,
                    'message_count': len(conversation_msgs)
                })

    # Sort conversations by seriousness score
    sorted_conversations = sorted(conversation_scores, key=lambda x: x['seriousness_score'])

    return {
        'overall_seriousness': overall_seriousness,
        'top_casual_conversations': sorted_conversations,
        'message_count': len(message_scores),
        'error': None
    }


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

                    # Show user analysis
                    st.subheader("Top 10 Users with Highest Preference Mismatches")
                    for _, row in top_mismatches.iterrows():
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

                    st.success("Analysis complete!")

                except Exception as e:
                    st.error(f"Analysis error: {str(e)}")
                    st.write("Please check your data format and try again.")

        # Chat Analysis
        if 'top_mismatches' in st.session_state:
            st.header("Chat Analysis")

            # Create user options from valid entries
            user_options = []
            for _, row in st.session_state.top_mismatches.iterrows():
                if pd.notna(row['name']) and pd.notna(row['city']):
                    name = str(row['name'])
                    city = str(row['city'])
                    user_options.append(f"{name} ({city})")

            if user_options:
                selected_option = st.selectbox("Select a user to analyze chat behavior:", user_options)

                if st.button("Analyze Chat Behavior"):
                    with st.spinner("Analyzing chat patterns (this may take a while due to rate limits)..."):
                        try:
                            # Extract name from selected option
                            selected_name = selected_option.split(' (')[0]
                            selected_user = st.session_state.top_mismatches[
                                st.session_state.top_mismatches['name'] == selected_name
                                ]['user_id'].iloc[0]

                            chat_analysis = analyze_chat_behavior(
                                st.session_state.dfs['messages'],
                                st.session_state.dfs['profiles'],
                                selected_user
                            )

                            if chat_analysis['error']:
                                st.warning(chat_analysis['error'])
                            else:
                                st.subheader(f"Chat Analysis for {selected_name}")
                                st.metric(
                                    "Overall Relationship Seriousness Score",
                                    f"{chat_analysis['overall_seriousness'] * 100:.1f}%"
                                )
                                st.write(f"Based on analysis of {chat_analysis['message_count']} messages")

                                # Display conversations
                                if chat_analysis['top_casual_conversations']:
                                    st.subheader("Conversations Ranked by Seriousness")
                                    for idx, convo in enumerate(chat_analysis['top_casual_conversations'], 1):
                                        with st.expander(
                                                f"Conversation {idx} - {convo['partner_name']} "
                                                f"(Seriousness Score: {convo['seriousness_score'] * 100:.1f}%)"
                                        ):
                                            # Filter messages for this conversation
                                            convo_messages = st.session_state.dfs['messages'][
                                                ((st.session_state.dfs['messages']['sender_id'] == selected_user) &
                                                 (st.session_state.dfs['messages']['receiver_id'] == convo[
                                                     'partner_id'])) |
                                                ((st.session_state.dfs['messages']['sender_id'] == convo[
                                                    'partner_id']) &
                                                 (st.session_state.dfs['messages']['receiver_id'] == selected_user))
                                                ].sort_values('created_at')

                                            for _, msg in convo_messages.iterrows():
                                                is_user = msg['sender_id'] == selected_user
                                                if is_user and pd.notna(msg['message']):
                                                    score = analyze_message_intent(msg['message'])
                                                    score_indicator = "🟢" if score > 0.7 else "🟡" if score > 0.4 else "🔴"
                                                else:
                                                    score_indicator = "👤"

                                                st.write(
                                                    f"[{msg['created_at']}] "
                                                    f"{score_indicator} {'🙋‍♂️ User' if is_user else '👤 Partner'}: "
                                                    f"{msg['message']}"
                                                )

                                # Final assessment
                                st.subheader("Final Assessment")
                                if chat_analysis['overall_seriousness'] < 0.4:
                                    st.warning("⚠️ High Risk: User shows strong patterns of non-serious behavior")
                                    st.write("- Majority of messages indicate casual or non-committal intent")
                                    st.write("- Low engagement with serious relationship topics")
                                    st.write("- May need monitoring for potential misuse of platform")
                                elif chat_analysis['overall_seriousness'] < 0.7:
                                    st.warning("⚠️ Moderate Risk: User shows mixed intent patterns")
                                    st.write("- Mix of serious and casual communication")
                                    st.write("- Inconsistent engagement with relationship topics")
                                    st.write("- May benefit from clearer communication about intentions")
                                else:
                                    st.success("✅ Low Risk: User appears to be seriously seeking a relationship")
                                    st.write("- Consistently demonstrates serious relationship intent")
                                    st.write("- Engages meaningfully in conversations")
                                    st.write("- Shows clear alignment with platform goals")

                        except Exception as e:
                            st.error(f"Error analyzing chat behavior: {str(e)}")
                            st.write("Please try again with a different user or check the data.")
            else:
                st.warning("No users available for analysis. Please run the preference analysis first.")

    except Exception as e:
        st.error(f"Failed to connect to MongoDB: {str(e)}")
        st.write("Please check your MongoDB connection settings and try again.")


if __name__ == "__main__":
    main()