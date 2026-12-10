import json

# Path to your JSON file
json_file_path = 'melishipping.json'

# Load JSON data from the file
with open(json_file_path, 'r') as file:
    data = json.load(file)

# Dictionary to store the count of each "type"
type_count = {}

# Iterate through each entry
for tracking_number, entry in data.items():
    # Check if the "logistic" section exists in the entry
    if 'logistic' in entry:
        logistic_info = entry['logistic']
        
        # Check if the "type" key exists in the "logistic" section
        if 'type' in logistic_info:
            logistic_type = logistic_info['type']
            
            # Increment the count for the current "type"
            type_count[logistic_type] = type_count.get(logistic_type, 0) + 1

# Print the results
for logistic_type, count in type_count.items():
    print(f'Type: {logistic_type}, Count: {count}')
