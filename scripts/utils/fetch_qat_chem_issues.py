import urllib.request
import json

url = "https://api.github.com/repos/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues?state=all&per_page=100"
req = urllib.request.Request(url, headers={'Accept': 'application/vnd.github.v3+json', 'User-Agent': 'Mozilla/5.0'})

keywords = ["N2", "FeMoco", "ground", "energy", "VQE", "chemistry", "Fe-S", "molecule", "fermion"]

try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode())
        
    print(f"Found {len(data)} total issues.")
    for issue in data:
        if 'pull_request' in issue:
            continue
            
        title = issue.get('title', '')
        body = issue.get('body', '')
        
        # Check if relevant
        is_relevant = any(k.lower() in title.lower() or k.lower() in body.lower() for k in keywords)
        if is_relevant:
            print(f"- Title: [{title}]({issue.get('html_url')})")
            print(f"  State: {issue.get('state')}")
            
            # Extract method and energy from body if present
            lines = body.split('\n')
            method = "Unknown"
            energy = "Unknown"
            for line in lines:
                if 'Method ' in line or 'Method  ' in line:
                    method = line.split('Method')[-1].strip()
                if 'Energy (Eh)' in line or 'Value' in line:
                    energy = line.split('Value')[-1].split('Energy (Eh)')[-1].strip()
            
            print(f"  Method: {method}")
            print(f"  Energy/Value: {energy}")
            print("-" * 50)
        
except Exception as e:
    print("Error:", e)
