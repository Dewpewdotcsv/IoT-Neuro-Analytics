import json
import re
import pandas as pd
import sys

def extract_data(html_path, csv_path):
    with open(html_path, 'r') as f:
        content = f.read()
    
    # Find the EMBEDDED_DATA array
    match = re.search(r'const EMBEDDED_DATA = (\[.*?\]);', content, re.DOTALL)
    if not match:
        print("Could not find EMBEDDED_DATA in the HTML file.")
        sys.exit(1)
        
    json_str = match.group(1)
    data = json.loads(json_str)
    
    df = pd.DataFrame(data)
    df.to_csv(csv_path, index=False)
    print(f"Successfully extracted {len(df)} rows to {csv_path}")

if __name__ == "__main__":
    extract_data('dashboard.html', 'data/dataset.csv')
