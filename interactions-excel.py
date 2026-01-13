import pandas as pd
from datetime import datetime, timedelta

# Create sample interaction data
interactions_data = {
    'interaction_id': range(1, 11),
    'partner_id': [f'P{i}' for i in range(101, 111)],
    'partner_age': [27, 33, 29, 24, 31, 36, 28, 30, 26, 34],
    'partner_gender': ['Female'] * 10,
    'partner_location': [
        'New York', 'Brooklyn', 'Queens', 'Jersey City', 'Manhattan',
        'Long Island', 'Staten Island', 'Hoboken', 'Yonkers', 'Bronx'
    ],
    'partner_education': [
        "Bachelor's", "Master's", "Bachelor's", "High School", "PhD",
        "Master's", "Bachelor's", "Master's", "Bachelor's", "Master's"
    ],
    'interaction_type': ['like', 'message', 'like', 'message', 'like',
                        'message', 'like', 'message', 'like', 'message'],
    'interaction_date': [
        (datetime.now() - timedelta(days=x)).strftime('%Y-%m-%d')
        for x in range(10)
    ],
    'match_status': ['matched', 'unmatched', 'matched', 'matched', 'unmatched',
                     'matched', 'unmatched', 'matched', 'matched', 'unmatched']
}

# Create DataFrame and save to Excel
interactions_df = pd.DataFrame(interactions_data)
interactions_df.to_excel('interactions.xlsx', index=False)