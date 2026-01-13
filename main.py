from flask import Flask, request, jsonify, render_template
import requests
from bs4 import BeautifulSoup

app = Flask(__name__)


# Route for home page
@app.route('/')
def home():
    return render_template('index.html')  # A simple HTML form for user input


# Route to handle search requests
@app.route('/search', methods=['POST'])
def search():
    destination = request.form.get('destination')
    days = request.form.get('days')
    month = request.form.get('month')

    # Example URL (modify as per target site)
    search_url = f"https://www.makemytrip.com/search?destination={destination}&days={days}&month={month}"

    try:
        # Fetch page content
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/85.0.4183.121 Safari/537.36'
        }
        response = requests.get(search_url, headers=headers)
        response.raise_for_status()

        # Parse content
        soup = BeautifulSoup(response.text, 'html.parser')

        # Scrape relevant details (modify based on site structure)
        results = []
        for item in soup.select('.result-item'):  # Adjust selector to match the site's structure
            title = item.select_one('.title').get_text(strip=True)
            price = item.select_one('.price').get_text(strip=True)
            link = item.select_one('a')['href']
            results.append({'title': title, 'price': price, 'link': link})

        return jsonify(results)

    except Exception as e:
        return jsonify({'error': str(e)})


if __name__ == '__main__':
    app.run(debug=True)
