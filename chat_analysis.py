import streamlit as st
import google.generativeai as genai
from datetime import datetime
import re


# Configure Gemini API
def initialize_gemini():
    genai.configure(api_key='api')
    model = genai.GenerativeModel('gemini-pro')
    return model


def analyze_conversation(model, chat_history):
    formatted_chat = "\n".join([f"{msg['user']}: {msg['message']}" for msg in chat_history])

    prompt = f"""
    Analyze the following chat conversation and determine if either User1 or User2 shows signs of dating or marriage-seeking behavior.
    You must return the analysis in exactly this format, with exactly these fields and numerical percentages between 0 and 100:

    User1:
    Dating-seeking: X%
    Marriage-seeking: Y%

    User2:
    Dating-seeking: Z%
    Marriage-seeking: W%

    Base your analysis on the conversation content, tone, and intent.
    Conversation:
    {formatted_chat}
    """

    try:
        response = model.generate_content(prompt)
        return parse_analysis_response(response.text)
    except Exception as e:
        return {
            'User1': {'dating': 0, 'marriage': 0},
            'User2': {'dating': 0, 'marriage': 0}
        }


def parse_analysis_response(response):
    # Initialize default structure
    analysis = {
        'User1': {'dating': 0, 'marriage': 0},
        'User2': {'dating': 0, 'marriage': 0}
    }

    try:
        # Extract percentages using regex
        dating_matches = re.findall(r'Dating-seeking:\s*(\d+)%', response)
        marriage_matches = re.findall(r'Marriage-seeking:\s*(\d+)%', response)

        if len(dating_matches) >= 2 and len(marriage_matches) >= 2:
            analysis['User1']['dating'] = int(dating_matches[0])
            analysis['User1']['marriage'] = int(marriage_matches[0])
            analysis['User2']['dating'] = int(dating_matches[1])
            analysis['User2']['marriage'] = int(marriage_matches[1])
    except Exception:
        pass

    return analysis


def display_chat_messages(messages, user):
    st.markdown("""
        <style>
        .chat-bubble {
            padding: 10px;
            border-radius: 15px;
            margin: 5px;
            display: inline-block;
            max-width: 70%;
        }
        .user1-bubble {
            background-color: 000000;
            float: left;
        }
        .user2-bubble {
            background-color: 000000;
            float: right;
        }
        </style>
    """, unsafe_allow_html=True)

    for msg in messages:
        if msg['user'] == user:
            st.markdown(
                f"""<div class="chat-bubble {'user1-bubble' if user == 'User1' else 'user2-bubble'}">
                    <small>{msg['timestamp']}</small><br>
                    {msg['message']}
                </div>""",
                unsafe_allow_html=True
            )
            st.markdown("<div style='clear: both'></div>", unsafe_allow_html=True)


def display_analysis_results(analysis):
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### User 1 Analysis")
        st.progress(analysis['User1']['dating'] / 100)
        st.write(f"Dating-seeking: {analysis['User1']['dating']}%")
        st.progress(analysis['User1']['marriage'] / 100)
        st.write(f"Marriage-seeking: {analysis['User1']['marriage']}%")

    with col2:
        st.markdown("### User 2 Analysis")
        st.progress(analysis['User2']['dating'] / 100)
        st.write(f"Dating-seeking: {analysis['User2']['dating']}%")
        st.progress(analysis['User2']['marriage'] / 100)
        st.write(f"Marriage-seeking: {analysis['User2']['marriage']}%")


def main():
    st.title("Chat Analysis App")

    # Initialize session state
    if 'chat_history' not in st.session_state:
        st.session_state.chat_history = []
    if 'analysis_result' not in st.session_state:
        st.session_state.analysis_result = {
            'User1': {'dating': 0, 'marriage': 0},
            'User2': {'dating': 0, 'marriage': 0}
        }

    # Clear chat button at the top
    if st.button("Clear Chat", key="clear_chat"):
        st.session_state.chat_history = []
        st.session_state.analysis_result = {
            'User1': {'dating': 0, 'marriage': 0},
            'User2': {'dating': 0, 'marriage': 0}
        }
        st.rerun()

    try:
        model = initialize_gemini()
    except Exception as e:
        st.error(f"Error initializing Gemini: {str(e)}")
        return

    # Create two columns for the chat interface
    col1, col2 = st.columns(2)

    # User 1 Column
    with col1:
        st.subheader("User 1")
        user1_message = st.text_input("Type a message", key="user1_input")
        if st.button("Send", key="send1"):
            if user1_message:
                st.session_state.chat_history.append({
                    'user': 'User1',
                    'message': user1_message,
                    'timestamp': datetime.now().strftime("%H:%M:%S")
                })
                st.session_state.analysis_result = analyze_conversation(model, st.session_state.chat_history)

        st.markdown("### User 1's Messages")
        display_chat_messages(st.session_state.chat_history, 'User1')

    # User 2 Column
    with col2:
        st.subheader("User 2")
        user2_message = st.text_input("Type a message", key="user2_input")
        if st.button("Send", key="send2"):
            if user2_message:
                st.session_state.chat_history.append({
                    'user': 'User2',
                    'message': user2_message,
                    'timestamp': datetime.now().strftime("%H:%M:%S")
                })
                st.session_state.analysis_result = analyze_conversation(model, st.session_state.chat_history)

        st.markdown("### User 2's Messages")
        display_chat_messages(st.session_state.chat_history, 'User2')

    # Analysis section with progress bars
    st.markdown("---")
    st.subheader("Relationship Analysis")
    if st.session_state.analysis_result:
        display_analysis_results(st.session_state.analysis_result)


if __name__ == "__main__":
    main()