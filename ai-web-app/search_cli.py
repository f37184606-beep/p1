import argparse
import sys
import os
from app import create_app
from app.services.crawler_service import search_baidu

def main():
    parser = argparse.ArgumentParser(description="Baidu Search Crawler CLI")
    parser.add_argument('--wd', type=str, required=True, help='Search keyword')
    parser.add_argument('--page', type=int, default=1, help='Page number')
    parser.add_argument('--limit', type=int, default=5, help='Number of results limit')
    
    args = parser.parse_args()
    
    app = create_app()
    with app.app_context():
        print(f"Searching for '{args.wd}' (Page {args.page}, Limit {args.limit})...")
        
        # We can pass a specific cookie if needed, or let the service use the default/DB one.
        # For CLI, we might want to allow passing cookie as arg too, but for now use default logic.
        results = search_baidu(args.wd, args.page, args.limit)
        
        if not results:
            print("No results found.")
            return

        print(f"\nFound {len(results)} results:\n")
        print("=" * 50)
        for i, res in enumerate(results, 1):
            print(f"[{i}] {res.get('title')}")
            print(f"Abstract: {res.get('abstract')}")
            print(f"Source: {res.get('source')}")
            print(f"URL: {res.get('url')}")
            print("-" * 50)

if __name__ == '__main__':
    # Add current directory to path to find app module
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    main()
