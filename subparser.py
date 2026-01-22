import sqlite3
import requests
from bs4 import BeautifulSoup
import time
from datetime import datetime


class ContentParser:
    """Parse article content from URLs and store in database."""
    
    def __init__(self, db_name='news_crawler.db'):
        """
        Initialize the content parser with database connection.
        
        Args:
            db_name (str): Name of the SQLite database file
        """
        self.db_name = db_name
        self.conn = None
        self.cursor = None
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        self.init_connection()
        self.create_context_table()
    
    def init_connection(self):
        """Initialize database connection."""
        try:
            self.conn = sqlite3.connect(self.db_name)
            self.cursor = self.conn.cursor()
            print(f"Connected to database: {self.db_name}")
        except sqlite3.Error as e:
            print(f"Database connection error: {e}")
    
    def create_context_table(self):
        """Create the context table if it doesn't exist."""
        try:
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS context (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    article_id INTEGER NOT NULL,
                    link TEXT NOT NULL,
                    content TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (article_id) REFERENCES articles(id)
                )
            ''')
            self.conn.commit()
            print("Context table created/verified")
        except sqlite3.Error as e:
            print(f"Error creating context table: {e}")
    
    def get_all_articles(self):
        """
        Retrieve all articles from the articles table.
        
        Returns:
            list: List of tuples containing (id, title, link)
        """
        try:
            self.cursor.execute('SELECT id, title, link FROM articles')
            articles = self.cursor.fetchall()
            print(f"Retrieved {len(articles)} articles from database")
            return articles
        except sqlite3.Error as e:
            print(f"Error retrieving articles: {e}")
            return []
    
    def fetch_article_content(self, url):
        """
        Fetch the HTML content from a URL.
        
        Args:
            url (str): The URL to fetch
        
        Returns:
            str: HTML content or None if fetch fails
        """
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            return response.text
        except requests.RequestException as e:
            print(f"Error fetching {url}: {e}")
            return None
    
    def parse_content(self, html_content):
        """
        Extract text content from HTML.
        
        Args:
            html_content (str): HTML content to parse
        
        Returns:
            str: Extracted text content
        """
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Look for common content containers
            content_selectors = [
                'article',
                '.article-content',
                '.post-content',
                '.content',
                'main',
                '.entry-content'
            ]
            
            content = None
            for selector in content_selectors:
                element = soup.select_one(selector)
                if element:
                    content = element
                    break
            
            # If no specific container found, get all text
            if content is None:
                content = soup.body if soup.body else soup
            
            # Get text and clean it
            text = content.get_text(separator='\n', strip=True)
            
            # Clean up extra whitespace
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            cleaned_text = '\n'.join(lines)
            
            return cleaned_text if cleaned_text else None
        
        except Exception as e:
            print(f"Error parsing content: {e}")
            return None
    
    def save_context(self, article_id, link, content):
        """
        Save extracted content to the context table.
        
        Args:
            article_id (int): ID of the article
            link (str): URL of the article
            content (str): Extracted text content
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            self.cursor.execute('''
                INSERT INTO context (article_id, link, content)
                VALUES (?, ?, ?)
            ''', (article_id, link, content))
            self.conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Error saving context: {e}")
            return False
    
    def process_all_articles(self, delay=1):
        """
        Process all articles: fetch content, parse, and save to database.
        
        Args:
            delay (int): Delay between requests in seconds (to be respectful)
        
        Returns:
            int: Number of successfully processed articles
        """
        articles = self.get_all_articles()
        
        if not articles:
            print("No articles to process")
            return 0
        
        processed_count = 0
        failed_count = 0
        
        print(f"\n{'='*100}")
        print(f"Starting to parse {len(articles)} articles...")
        print(f"{'='*100}\n")
        
        for idx, (article_id, title, link) in enumerate(articles, 1):
            print(f"[{idx}/{len(articles)}] Processing: {title[:60]}...")
            
            # Fetch content
            html_content = self.fetch_article_content(link)
            if html_content is None:
                print(f"  ✗ Failed to fetch content")
                failed_count += 1
                time.sleep(delay)
                continue
            
            # Parse content
            parsed_content = self.parse_content(html_content)
            if parsed_content is None:
                print(f"  ✗ Failed to parse content")
                failed_count += 1
                time.sleep(delay)
                continue
            
            # Save to database
            if self.save_context(article_id, link, parsed_content):
                content_length = len(parsed_content)
                print(f"  ✓ Saved ({content_length} characters)")
                processed_count += 1
            else:
                print(f"  ✗ Failed to save to database")
                failed_count += 1
            
            # Be respectful to the server
            time.sleep(delay)
        
        print(f"\n{'='*100}")
        print(f"Processing Complete!")
        print(f"Successfully processed: {processed_count}")
        print(f"Failed: {failed_count}")
        print(f"{'='*100}\n")
        
        return processed_count
    
    def get_context_by_article(self, article_id):
        """
        Retrieve context for a specific article.
        
        Args:
            article_id (int): ID of the article
        
        Returns:
            dict: Context data or None
        """
        try:
            self.cursor.execute('''
                SELECT id, article_id, link, content, created_at 
                FROM context 
                WHERE article_id = ?
            ''', (article_id,))
            result = self.cursor.fetchone()
            
            if result:
                return {
                    'id': result[0],
                    'article_id': result[1],
                    'link': result[2],
                    'content': result[3],
                    'created_at': result[4]
                }
            return None
        except sqlite3.Error as e:
            print(f"Error retrieving context: {e}")
            return None
    
    def display_context_summary(self):
        """Display a summary of all context records."""
        try:
            self.cursor.execute('''
                SELECT COUNT(*) as total, 
                       SUM(LENGTH(content)) as total_chars
                FROM context
            ''')
            result = self.cursor.fetchone()
            total = result[0] if result[0] else 0
            total_chars = result[1] if result[1] else 0
            
            print(f"\n{'='*100}")
            print(f"CONTEXT TABLE SUMMARY")
            print(f"{'='*100}")
            print(f"Total parsed articles: {total}")
            print(f"Total content characters: {total_chars:,}")
            print(f"{'='*100}\n")
            
            # Show recent entries
            self.cursor.execute('''
                SELECT c.id, a.title, LENGTH(c.content) as char_count, c.created_at
                FROM context c
                JOIN articles a ON c.article_id = a.id
                ORDER BY c.created_at DESC
                LIMIT 10
            ''')
            
            recent = self.cursor.fetchall()
            if recent:
                print("Recent parsed articles:\n")
                for record_id, title, char_count, created_at in recent:
                    print(f"ID: {record_id} | Title: {title[:60]}...")
                    print(f"  Content size: {char_count:,} chars | Created: {created_at}\n")
        
        except sqlite3.Error as e:
            print(f"Error displaying summary: {e}")
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            print("Database connection closed")


def main():
    """Main function to run the content parser."""
    parser = ContentParser('news_crawler.db')
    
    # Process all articles and extract their content
    parser.process_all_articles(delay=1)
    
    # Display summary of parsed content
    parser.display_context_summary()
    
    # Close connection
    parser.close()


if __name__ == '__main__':
    main()
