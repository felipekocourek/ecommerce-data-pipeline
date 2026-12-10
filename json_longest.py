import json

# Function to flatten a nested JSON structure
def flatten_json(y, parent_key='', sep='_'):
    out = {}

    def flatten(x, name=""):
        if type(x) is dict:
            for a in x:
                flatten(x[a], parent_key + sep + a + sep)
        elif type(x) is list:
            i = 0
            for a in x:
                flatten(a, parent_key + sep + str(i) + sep)
                i += 1
        else:
            if name:
                out[parent_key + sep + name[:-1]] = x
                print(f"Field: {parent_key + sep + name[:-1]}, Value: {x}")
            else:
                out[parent_key[:-1]] = x
                print(f"Field: {parent_key[:-1]}, Value: {x}")

    flatten(y)
    return out


# Function to rank JSON fields by count
def rank_json_fields(json_data):
    try:
        # Create a dictionary to store field counts
        field_count = {}

        # Flatten the JSON structure to make it easier to count fields
        flattened_data = [flatten_json(item) for item in json_data]

        # Iterate through the flattened data
        for item in flattened_data:
            for field in item:
                if field not in field_count:
                    field_count[field] = 1
                else:
                    field_count[field] += 1

        # Sort the fields by count in descending order
        sorted_fields = sorted(field_count.items(), key=lambda x: x[1], reverse=True)

        # Print the ranked fields by count
        print("\nRanked Fields by Count:")
        for field, count in sorted_fields:
            print(f"{field}: {count}")

    except Exception as e:
        print("An error occurred:", str(e))

# Specify the JSON file path
json_file_path = 'melishipping.json'  # Change this to the path of your JSON file

try:
    # Read the JSON file
    with open(json_file_path, 'r') as file:
        json_data = json.load(file)

    # Call the function to rank JSON fields by count
    rank_json_fields(json_data)

except FileNotFoundError:
    print("File not found:", json_file_path)
except json.JSONDecodeError:
    print("Invalid JSON format in the file:", json_file_path)
except Exception as e:
    print("An error occurred:", str(e))
