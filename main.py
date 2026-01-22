import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import sys
import sqlite3
from datetime import datetime


class NewsDatabase:
    """Handle all database operations for news articles."""
    
    def __init__(self, db_name='news_crawler.db'):
        """
        Initialize the database connection and create table if needed.
        
        Args:
            db_name (str): Name of the SQLite database file
        """
        self.db_name = db_name
        self.conn = None
        self.cursor = None
        self.init_database()
    
    def init_database(self):
        """Create database connection and initialize the articles table."""
        try:
            self.conn = sqlite3.connect(self.db_name)
            self.cursor = self.conn.cursor()
            
            # Create table with specified columns
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS articles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    link TEXT UNIQUE NOT NULL,
                    is_parsed INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            self.conn.commit()
            print(f"Database initialized: {self.db_name}")
        except sqlite3.Error as e:
            print(f"Database error: {e}")
    
    def insert_article(self, title, link, is_parsed=0):
        """
        Insert a single article into the database.
        
        Args:
            title (str): Article title
            link (str): Article link
            is_parsed (int): Whether the article has been parsed (0 or 1)
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            self.cursor.execute('''
                INSERT INTO articles (title, link, is_parsed)
                VALUES (?, ?, ?)
            ''', (title, link, is_parsed))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            # Link already exists, skip it
            return False
        except sqlite3.Error as e:
            print(f"Error inserting article: {e}")
            return False
    
    def insert_articles_batch(self, articles):
        """
        Insert multiple articles into the database.
        
        Args:
            articles (list): List of dictionaries with 'title' and 'link'
        
        Returns:
            int: Number of articles successfully inserted
        """
        inserted_count = 0
        for article in articles:
            if self.insert_article(article['title'], article['link']):
                inserted_count += 1
        
        if inserted_count > 0:
            print(f"Inserted {inserted_count} new articles into database")
        return inserted_count
    
    def get_all_articles(self):
        """
        Retrieve all articles from the database.
        
        Returns:
            list: List of tuples containing article data
        """
        try:
            self.cursor.execute('SELECT id, title, link, is_parsed, created_at FROM articles')
            return self.cursor.fetchall()
        except sqlite3.Error as e:
            print(f"Error retrieving articles: {e}")
            return []
    
    def get_unparsed_articles(self):
        """
        Retrieve all articles that haven't been parsed yet.
        
        Returns:
            list: List of tuples containing unparsed article data
        """
        try:
            self.cursor.execute('SELECT id, title, link FROM articles WHERE is_parsed = 0')
            return self.cursor.fetchall()
        except sqlite3.Error as e:
            print(f"Error retrieving unparsed articles: {e}")
            return []
    
    def mark_as_parsed(self, article_id):
        """
        Mark an article as parsed.
        
        Args:
            article_id (int): ID of the article to mark as parsed
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            self.cursor.execute('UPDATE articles SET is_parsed = 1 WHERE id = ?', (article_id,))
            self.conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Error updating article: {e}")
            return False
    
    def display_all_articles(self):
        """Display all articles from the database in a formatted way."""
        articles = self.get_all_articles()
        
        if not articles:
            print("No articles in database.")
            return
        
        print(f"\n{'='*100}")
        print(f"Total articles in database: {len(articles)}")
        print(f"{'='*100}\n")
        
        for article_id, title, link, is_parsed, created_at in articles:
            status = "✓ Parsed" if is_parsed else "✗ Not Parsed"
            print(f"ID: {article_id} | Status: {status}")
            print(f"Title: {title}")
            print(f"Link: {link}")
            print(f"Added: {created_at}")
            print()
    
    def close(self):
        """Close the database connection."""
        if self.conn:
            self.conn.close()



class NewsCrawler:
    def __init__(self, news_url, database=None):
        """
        Initialize the NewsCrawler with a news URL.
        
        Args:
            news_url (str): The URL of the news page to crawl
            database (NewsDatabase): Optional database instance for saving articles
        """
        self.news_url = news_url
        self.database = database
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        self.articles = []

    def fetch_page(self):
        """
        Fetch the news page content.
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            response = requests.get(self.news_url, headers=self.headers, timeout=10)
            response.raise_for_status()
            self.soup = BeautifulSoup(response.content, 'html.parser')
            return True
        except requests.RequestException as e:
            print(f"Error fetching the page: {e}")
            return False

    def extract_news(self):
        """
        Extract all news links and titles from the page.
        
        Returns:
            list: List of dictionaries containing 'title' and 'link'
        """
        if not hasattr(self, 'soup'):
            print("Please fetch the page first!")
            return []

        # Look for common news link patterns
        selectors = [
            'a[href*="/article"]',
            'a[href*="/news"]',
            'a[href*="/post"]',
            'h2 a', 'h3 a',
            'article a',
            '.news-item a',
            '.article-link'
        ]

        found_links = set()  # To avoid duplicates

        for selector in selectors:
            links = self.soup.select(selector)
            for link in links:
                href = link.get('href')
                title = link.get_text(strip=True)

                if href and title:
                    # Convert relative URLs to absolute
                    absolute_url = urljoin(self.news_url, href)
                    
                    # Avoid duplicates
                    if absolute_url not in found_links:
                        found_links.add(absolute_url)
                        self.articles.append({
                            'title': title,
                            'link': absolute_url
                        })

        return self.articles

    def display_results(self):
        """
        Display the extracted news articles in a formatted way.
        """
        if not self.articles:
            print("No articles found.")
            return

        print(f"\n{'='*80}")
        print(f"Found {len(self.articles)} news articles:")
        print(f"{'='*80}\n")

        for idx, article in enumerate(self.articles, 1):
            print(f"{idx}. Title: {article['title']}")
            print(f"   Link: {article['link']}")
            print()

    def save_to_file(self, filename='news_articles.txt'):
        """
        Save the extracted articles to a text file.
        
        Args:
            filename (str): Name of the output file
        """
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"News Articles extracted from: {self.news_url}\n")
                f.write(f"Total articles found: {len(self.articles)}\n")
                f.write("="*80 + "\n\n")

                for idx, article in enumerate(self.articles, 1):
                    f.write(f"{idx}. Title: {article['title']}\n")
                    f.write(f"   Link: {article['link']}\n\n")

            print(f"Articles saved to {filename}")
        except Exception as e:
            print(f"Error saving to file: {e}")

    def run(self, save_file=False, save_to_db=False):
        """
        Run the complete crawling process.
        
        Args:
            save_file (bool): Whether to save results to a text file
            save_to_db (bool): Whether to save results to the database
        """
        print(f"Crawling: {self.news_url}")
        print("Fetching page...")

        if self.fetch_page():
            print("Extracting articles...")
            self.extract_news()
            self.display_results()

            if save_to_db and self.database:
                print("Saving to database...")
                count = self.database.insert_articles_batch(self.articles)
                print(f"Successfully added {count} new articles to the database")

            if save_file:
                self.save_to_file()
        else:
            print("Failed to crawl the page.")


def main(news_url):
    """
    Main function to run the news crawler.
    """
    # Initialize database
    db = NewsDatabase('news_crawler.db')
    
    if len(sys.argv) < 2:
        # Default example URL (you can replace this with any news site)
        # news_url = "https://www.indiatoday.in/business"
        if not news_url:
            print("No URL provided. Exiting.")
            sys.exit(1)
    else:
        news_url = sys.argv[1]

    # Validate URL
    if not news_url.startswith(('http://', 'https://')):
        news_url = 'https://' + news_url

    crawler = NewsCrawler(news_url, database=db)
    save_file = '--save' in sys.argv
    save_to_db = '--db' in sys.argv or True  # Default to saving to database
    
    crawler.run(save_file=save_file, save_to_db=save_to_db)
    
    # Show database contents
    print("\n" + "="*100)
    print("DATABASE CONTENTS:")
    print("="*100)
    db.display_all_articles()
    
    # Close database connection
    db.close()


business_news_websites = [
    "https://www.bloomberg.com",
    "https://www.reuters.com/business",
    "https://www.cnbc.com",
    "https://www.ft.com",
    "https://www.wsj.com",
    "https://www.forbes.com",
    "https://www.businessinsider.com",
    "https://www.economist.com",
    "https://www.marketwatch.com",
    "https://www.moneycontrol.com",
    "https://www.livemint.com",
    "https://economictimes.indiatimes.com",
    "https://www.hindustantimes.com/business",
    "https://www.theguardian.com/business",
    "https://www.nytimes.com/section/business",
    "https://fortune.com",
    "https://www.cnn.com/business",
    "https://www.investing.com",
    "https://www.financialexpress.com",
    "https://www.businesstoday.in"
]

import time
if __name__ == '__main__':
    for link in business_news_websites: 
        main(link)
        time.sleep(2)  # Sleep for 2 seconds between requests to avoid overwhelming servers
