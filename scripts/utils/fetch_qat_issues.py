import urllib.request
import json

url = "https://api.github.com/repos/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues?state=all&per_page=100"
req = urllib.request.Request(url, headers={'Accept': 'application/vnd.github.v3+json', 'User-Agent': 'Mozilla/5.0'})

try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode())
        
    for issue in data:
        # Ignore pull requests
        if 'pull_request' in issue:
            continue
            
        print(f"Title: {issue.get('title')}")
        print(f"URL: {issue.get('html_url')}")
        print(f"State: {issue.get('state')}")
        
        body = issue.get('body')
        if body:
            # Print first 200 chars to avoid huge logs
            print("Body Snippet:", body[:200].replace('\n', ' '))
        print("-" * 50)
        
except Exception as e:
    print("Error:", e)
