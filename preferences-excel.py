import pandas as pd
import random
from datetime import datetime, timedelta
import numpy as np

# Indian cities with their common areas
INDIAN_CITIES = {
    'Mumbai': ['Andheri', 'Bandra', 'Powai', 'Juhu', 'Worli', 'Colaba'],
    'Delhi': ['South Delhi', 'Dwarka', 'Rohini', 'Vasant Kunj', 'Connaught Place'],
    'Bangalore': ['Koramangala', 'Indiranagar', 'Whitefield', 'HSR Layout', 'JP Nagar'],
    'Hyderabad': ['Hitech City', 'Gachibowli', 'Banjara Hills', 'Jubilee Hills'],
    'Chennai': ['T Nagar', 'Adyar', 'Anna Nagar', 'Velachery', 'Mylapore'],
    'Pune': ['Koregaon Park', 'Baner', 'Viman Nagar', 'Kalyani Nagar']
}

# Common Indian names
FIRST_NAMES = [
    'Aarav', 'Vihaan', 'Arjun', 'Kabir', 'Aditya', 'Vivaan', 'Ananya', 'Diya',
    'Saanvi', 'Anika', 'Ishaan', 'Riya', 'Priya', 'Rohan', 'Neha', 'Rahul',
    'Zara', 'Advait', 'Ishita', 'Sahil'
]

LAST_NAMES = [
    'Sharma', 'Patel', 'Kumar', 'Singh', 'Gupta', 'Shah', 'Mehta', 'Verma',
    'Desai', 'Reddy', 'Iyer', 'Nair', 'Rao', 'Malhotra', 'Joshi'
]

INTERESTS = [
    'cricket', 'bollywood movies', 'traveling', 'cooking', 'yoga', 'reading',
    'photography', 'music', 'dancing', 'fitness', 'meditation', 'art',
    'badminton', 'writing', 'gardening', 'café hopping', 'trekking'
]

OCCUPATIONS = [
    'Software Engineer', 'Data Scientist', 'Doctor', 'Lawyer', 'Entrepreneur',
    'Chartered Accountant', 'Teacher', 'Marketing Manager', 'Bank Manager',
    'Consultant', 'Architect', 'Designer', 'Professor', 'Business Analyst'
]


def generate_user_profiles(num_users=100):
    profiles = []

    for i in range(num_users):
        user_id = f'U{str(i + 1).zfill(3)}'
        city = random.choice(list(INDIAN_CITIES.keys()))
        area = random.choice(INDIAN_CITIES[city])

        profile = {
            'user_id': user_id,
            'name': f'{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}',
            'age': random.randint(23, 40),
            'gender': random.choice(['Male', 'Female']),
            'city': city,
            'area': area,
            'occupation': random.choice(OCCUPATIONS),
            'education': random.choice(["Bachelor's", "Master's", "PhD"]),
            'interests': ', '.join(random.sample(INTERESTS, random.randint(3, 6))),
            'relationship_goal': random.choice(['Long-term relationship', 'Marriage', 'Dating'])
        }
        profiles.append(profile)

    return pd.DataFrame(profiles)


def generate_preferences(num_users=100):
    preferences = []

    for i in range(num_users):
        user_id = f'U{str(i + 1).zfill(3)}'
        age_min = random.randint(23, 35)

        pref = {
            'user_id': user_id,
            'age_min': age_min,
            'age_max': age_min + random.randint(3, 8),
            'preferred_gender': 'Male' if random.random() < 0.48 else 'Female',
            'city_preference': random.choice(list(INDIAN_CITIES.keys())),
            'max_distance': random.choice([10, 15, 20, 25, 30]),
            'education_min': random.choice(["Bachelor's", "Master's"]),
            'relationship_type': random.choice(['Long-term relationship', 'Marriage', 'Dating']),
            'preferred_interests': ', '.join(random.sample(INTERESTS, random.randint(2, 4))),
            'deal_breakers': random.choice(['smoking', 'drinking', 'none'])
        }
        preferences.append(pref)

    return pd.DataFrame(preferences)


def generate_interactions(user_profiles, num_interactions_per_user=20):
    interactions = []

    for user in user_profiles.itertuples():
        for _ in range(num_interactions_per_user):
            # Generate partner details
            partner_id = f'P{random.randint(1000, 9999)}'
            partner_city = random.choice(list(INDIAN_CITIES.keys()))

            interaction = {
                'user_id': user.user_id,
                'interaction_id': f'I{random.randint(10000, 99999)}',
                'partner_id': partner_id,
                'partner_age': random.randint(23, 40),
                'partner_gender': 'Male' if user.gender == 'Female' else 'Female',
                'partner_city': partner_city,
                'partner_area': random.choice(INDIAN_CITIES[partner_city]),
                'partner_education': random.choice(["Bachelor's", "Master's", "PhD"]),
                'interaction_type': random.choice(['like', 'message', 'view']),
                'interaction_date': (datetime.now() - timedelta(days=random.randint(1, 90))).strftime('%Y-%m-%d'),
                'match_status': random.choice(['matched', 'unmatched', 'pending'])
            }
            interactions.append(interaction)

    return pd.DataFrame(interactions)


# Generate and save data
user_profiles = generate_user_profiles(100)
preferences = generate_preferences(100)
interactions = generate_interactions(user_profiles)

# Save to Excel files
user_profiles.to_excel('profile.xlsx', index=False)
preferences.to_excel('preferences.xlsx', index=False)
interactions.to_excel('interactions.xlsx', index=False)

print("Generated profiles:", len(user_profiles))
print("Generated preferences:", len(preferences))
print("Generated interactions:", len(interactions))
print("Files saved successfully!")