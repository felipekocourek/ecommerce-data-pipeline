import requests
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter
from datetime import datetime, timedelta
import json
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Constants
BASE_URL = os.getenv('BASE_URL')
CLIENT_ID = os.getenv('KOMMO_CLIENT_ID')
CLIENT_SECRET = os.getenv('KOMMO_CLIENT_SECRET')
KOMMO_REFRESH_TOKEN = os.getenv('KOMMO_REFRESH_TOKEN')
KOMMO_SUBDOMAIN = os.getenv('KOMMO_SUBDOMAIN')
KOMMO_REDIRECT_URI = os.getenv('KOMMO_REDIRECT_URI')
datetimestamp = datetime(2023, 9, 9, 0, 0, 0)

# You can keep the original convert_unix_timestamp function as is
def convert_unix_timestamp(timestamp):
    if isinstance(timestamp, int):
        return datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')
    elif isinstance(timestamp, str):
        try:
            return datetime.strptime(timestamp, '%Y-%m-%dT%H:%M:%S.%fZ').strftime('%Y-%m-%d %H:%M:%S')
        except ValueError:
            return timestamp  # Return the original timestamp for unexpected timestamp formats
    else:
        return timestamp  # Return the original timestamp for invalid timestamp types

# Generate a new access token using the provided refresh token from the .env file
def generate_access_token():
    print('Generating access token...')
    url = f'https://{KOMMO_SUBDOMAIN}.kommo.com/oauth2/access_token'
    data = {
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
        'grant_type': 'refresh_token',
        'refresh_token': KOMMO_REFRESH_TOKEN,
        'redirect_uri': KOMMO_REDIRECT_URI
    }
    response = requests.post(url, json=data)
    if response.status_code == 200:
        # Save the new refresh token to the .env file
        save_refresh_token(response.json()['refresh_token'])
        return response.json()['access_token'], response.json()['refresh_token']
    else:
        print(f'Failed to generate access token: {response.content}')
        raise Exception('Failed to generate access token')

def save_refresh_token(kommo_refresh_token):
    # Open the .env file and read its lines into a list
    with open('.env', 'r') as file:
        lines = file.readlines()
    # Find the line that starts with 'KOMMO_REFRESH_TOKEN=' and update it
    for i, line in enumerate(lines):
        if line.startswith('KOMMO_REFRESH_TOKEN='):
            lines[i] = f'KOMMO_REFRESH_TOKEN={kommo_refresh_token}\n'
    # Write the updated lines back to the .env file
    with open('.env', 'w') as file:
        file.writelines(lines)

def get_all_contacts_information(kommo_access_token, datetimestamp):
    print('Getting contact information with updated_at filter...')
    url = f'{BASE_URL}/api/v4/contacts'
    headers = {
        'Authorization': f'Bearer {kommo_access_token}',
        'Content-Type': 'application/hal+json'
    }
    contacts_data = []

    # Set up session with retry mechanism
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=0.1, status_forcelist=[500, 502, 503, 504])
    session.mount('https://', HTTPAdapter(max_retries=retries))
    next_page_url = None  # Initialize next page URL

    while True:
        if next_page_url:
            url = next_page_url  # Use the next page URL if available
        params = {
            'with': 'custom_fields_values',  # Include custom field values
            'limit': 250,
            'order[updated_at]': 'desc'
        }
        response = session.get(url, headers=headers, params=params, timeout=30)
            
        if response.status_code == 200:
            current_page_contacts = response.json()['_embedded']['contacts']

            # Check the updated_at timestamp of the last contact
            last_contact_updated_at = convert_unix_timestamp(current_page_contacts[-1]['updated_at'])
            last_contact_updated_at_datetime = datetime.strptime(last_contact_updated_at, '%Y-%m-%d %H:%M:%S')

            for contact in current_page_contacts:
                # Extract contact information
                contact_info = {
                    'id': contact['id'],
                    'name': contact['name'],
                    'phone': None,
                    'email': None,
                    'dni_cuit': None,
                    'localidad': None,
                    'codigo_postal': None,
                    'direccion': None,
                    'tipo_documento': None,
                    'situacion_iva': None,
                    'provincia': None
                }

                # Extract custom field values using the method you like
                if 'custom_fields_values' in contact:
                    custom_fields = contact['custom_fields_values']
                    if custom_fields:
                        for field in custom_fields:
                            field_name = field.get('field_name')
                            if field_name == 'Phone':
                                values = field.get('values', [])
                                if values:
                                    contact_info['phone'] = values[0].get('value')
                            elif field_name == 'Email':
                                values = field.get('values', [])
                                if values:
                                    contact_info['email'] = values[0].get('value')
                            elif field_name == 'DNI o CUIT':
                                values = field.get('values', [])
                                if values:
                                    contact_info['dni_cuit'] = values[0].get('value')
                            elif field_name == 'Localidad':
                                values = field.get('values', [])
                                if values:
                                    contact_info['localidad'] = values[0].get('value')
                            elif field_name == 'Código Postal':
                                values = field.get('values', [])
                                if values:
                                    contact_info['codigo_postal'] = values[0].get('value')

                            # Add extraction for new fields
                            elif field_name == 'Tipo Documento':
                                values = field.get('values', [])
                                if values:
                                    contact_info['tipo_documento'] = values[0].get('value')
                            elif field_name == 'Situación IVA':
                                values = field.get('values', [])
                                if values:
                                    contact_info['situacion_iva'] = values[0].get('value')
                            elif field_name == 'Provincia':
                                values = field.get('values', [])
                                if values:
                                    contact_info['provincia'] = values[0].get('value')
                contacts_data.append(contact_info)

            # Stop fetching if the last contact's "updated_at" is not later than datetimestamp
            if last_contact_updated_at_datetime <= datetimestamp + timedelta(days=15):
                break

            if '_links' in response.json() and 'next' in response.json()['_links']:
                next_page_url = response.json()['_links']['next']['href']
            else:
                break  # No more pages to fetch, exit the loop
        else:
            print(f'Failed to get contact information: {response.content}')
            raise Exception('Failed to get contact information')

    return contacts_data


#Get contacts information, uses the contact id list from get lead information to make an individual request for each contact
def get_contacts_information(kommo_access_token, filtered_leads_data, lastrundatetimestamp):
    print('Getting contact information from filtered leads...')
    url_base = f'{BASE_URL}/api/v4/contacts'
    headers = {
        'Authorization': f'Bearer {kommo_access_token}',
        'Content-Type': 'application/hal+json',
        'order[updated_at]': 'desc' 
    }
    contacts_data = []
    # Set up session with retry mechanism
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=0.1, status_forcelist=[500, 502, 503, 504])
    session.mount('https://', HTTPAdapter(max_retries=retries))
    for lead in filtered_leads_data:
        updated_at = lead.get('updated_at')
        if updated_at is not None:
            updated_at_datetime = datetime.strptime(updated_at, '%Y-%m-%d %H:%M:%S')
            if updated_at_datetime >= lastrundatetimestamp:
                contact_id = lead.get('contact_id')
                if contact_id is not None:
                    url = f'{url_base}/{contact_id}'
                    response = session.get(url, headers=headers, timeout=30)
                    if response.status_code == 200:
                        contact_info = response.json()
                        # Extract contact information as needed
                        contact_data = {
                            'id': contact_info['id'],
                            'name': contact_info['name'],
                            'phone': None,
                            'email': None,
                            'dni_cuit': None,
                            'localidad': None,
                            'codigo_postal': None,
                            'direccion': None,
                            'tipo_documento': None,  # Add tipo documento
                            'situacion_iva': None,    # Add situacion iva
                            'provincia': None        # Add provincia
                        }
                        # Extract custom field values if they exist
                        if 'custom_fields_values' in contact_info:
                            custom_fields = contact_info['custom_fields_values']
                            if custom_fields:
                                for field in custom_fields:
                                    field_name = field.get('field_name')
                                    if field_name == 'Phone':
                                        values = field.get('values', [])
                                        if values:
                                            contact_data['phone'] = values[0].get('value')
                                    elif field_name == 'Email':
                                        values = field.get('values', [])
                                        if values:
                                            contact_data['email'] = values[0].get('value')
                                    elif field_name == 'DNI o CUIT':
                                        values = field.get('values', [])
                                        if values:
                                            contact_data['dni_cuit'] = values[0].get('value')
                                    elif field_name == 'Localidad':
                                        values = field.get('values', [])
                                        if values:
                                            contact_data['localidad'] = values[0].get('value')
                                    elif field_name == 'Código Postal':
                                        values = field.get('values', [])
                                        if values:
                                            contact_data['codigo_postal'] = values[0].get('value')
                                    
                                    # Add extraction for new fields
                                    elif field_name == 'Tipo Documento':
                                        values = field.get('values', [])
                                        if values:
                                            contact_data['tipo_documento'] = values[0].get('value')
                                    elif field_name == 'Situación IVA':
                                        values = field.get('values', [])
                                        if values:
                                            contact_data['situacion_iva'] = values[0].get('value')
                                    elif field_name == 'Provincia':
                                        values = field.get('values', [])
                                        if values:
                                            contact_data['provincia'] = values[0].get('value')
                        contacts_data.append(contact_data)
                    else:
                        print(f'Failed to get contact information: {response.content}')
                        raise Exception(f'Failed to get contact information for contact ID {contact_id}')
    return contacts_data

#Get lead information, uses the datetimestamp to filter the leads
def get_lead_and_catalog_element_information(kommo_access_token, datetimestamp):
    print('Getting lead and catalog element information...')
    url = f'{BASE_URL}/api/v4/leads'
    headers = {
        'Authorization': f'Bearer {kommo_access_token}',
        'Content-Type': 'application/hal+json'
    }
    params = {
        'with': 'catalog_elements,contacts',
        'limit': 250,
        'page': 1,
        'order[updated_at]': 'desc'
    }
    lead_info_list = []  # New list to store lead information
    catalog_elements_data = []  # New list to store catalog element data

    # Set up session with retry mechanism
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=0.1, status_forcelist=[500, 502, 503,504])
    session.mount('https://', HTTPAdapter(max_retries=retries))

    # Map group IDs to meaningful statuses
    group_id_mapping = {
        142: "Lead ganado",
        53738283: "Conversacion abierta",
        53781207: "Decidiendo la compra",
        537782319: "Visita al local",
        53799987: "Re-pesca",
        143: "Lead perdido",
        54835815: "Oportunidades Especiales"
    }

    while True:
        response = session.get(url, headers=headers, params=params, timeout=30)

        if response.status_code != 200:
            print(f'Failed to get lead information: {response.content}')
            raise Exception('Failed to get lead information')

        current_page_leads = response.json().get('_embedded', {}).get('leads', [])

        if not current_page_leads:
            break  # No more leads to fetch

        for lead in current_page_leads:
            custom_fields = {}
            contact_id = None
            catalog_elements = []

            if 'custom_fields_values' in lead and lead['custom_fields_values']:
                custom_fields = {field['field_name']: field['values'][0]['value'] for field in lead['custom_fields_values']}
            
            if '_embedded' in lead:
                if 'catalog_elements' in lead['_embedded']:
                    catalog_elements = lead['_embedded']['catalog_elements']
                
                if 'contacts' in lead['_embedded'] and lead['_embedded']['contacts']:
                    contact_id = lead['_embedded']['contacts'][0]['id']

            status_id = group_id_mapping.get(lead['status_id'])

            lead_info = {
                'id': lead['id'],
                'name': lead['name'],
                'price': max(int(lead['price']), 0),
                'responsible_user_id': lead['responsible_user_id'],
                'status_id': status_id,
                'created_at': convert_unix_timestamp(lead.get('created_at')),
                'updated_at': convert_unix_timestamp(lead.get('updated_at')),
                'closed_at': convert_unix_timestamp(lead.get('closed_at')),
                'factura': custom_fields.get('Factura'),
                'contact_id': contact_id,
                'entrega': custom_fields.get('Entrega'),
                'tags': ', '.join([tag['name'] for tag in lead.get('_embedded', {}).get('tags', [])]) if '_embedded' in lead and 'tags' in lead['_embedded'] else None,
                'fuente': custom_fields.get('Fuente'),
            }

            lead_info_list.append(lead_info)

            for catalog_element in catalog_elements:
                catalog_element_id = catalog_element.get('id') if 'id' in catalog_element else None
                quantity = catalog_element.get('metadata', {}).get('quantity')

                catalog_element_info = {
                    'lead_id': lead['id'],
                    'catalog_element_id': catalog_element_id,
                    'quantity': quantity,
                }
                catalog_elements_data.append(catalog_element_info)

        if '_links' in response.json() and 'next' in response.json()['_links']:
            next_page_url = response.json()['_links']['next']['href']
            last_lead_updated_at =convert_unix_timestamp(current_page_leads[-1]['updated_at'])
            last_lead_updated_at_datetime = datetime.strptime(last_lead_updated_at, '%Y-%m-%d %H:%M:%S')

            if last_lead_updated_at_datetime <= datetimestamp:
                break  # Stop fetching if "updated_at" is not later than datetimestamp

            params['page'] += 1
            url = next_page_url
        else:
            break

    return lead_info_list, catalog_elements_data

# Print information to a JSON file
def print_to_json(lead_data, output_file):
    """
    Print lead information to a JSON file.
    Args:
        lead_data (list): List of dictionaries containing lead information.
        output_file (str): The name of the output JSON file.
    """
    with open(output_file, 'w') as json_file:
        json.dump(lead_data, json_file, indent=4)

# Print information to a CSV file
def raw_data_to_json(kommo_access_token):
    print('Getting raw contacts information...')
    url = f'{BASE_URL}/api/v4/contacts'
    headers = {
        'Authorization': f'Bearer {kommo_access_token}',
        'Content-Type': 'application/hal+json'
    }
    params = {
        'with': 'catalog_elements,leads,customers',
        'limit': 250,
        'page': 1
    }
    raw_contacts_data = []

    # Set up session with retry mechanism
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=0.1, status_forcelist=[500, 502, 503, 504])
    session.mount('https://', HTTPAdapter(max_retries=retries))
    has_more_pages = True
    while has_more_pages:
        response = session.get(url, headers=headers, params=params, timeout=30)
        if response.status_code == 200:
            current_page_contacts = response.json().get('_embedded', {}).get('contacts', [])
            raw_contacts_data.extend(current_page_contacts)

            if '_links' in response.json() and 'next' in response.json()['_links']:
                next_page_url = response.json()['_links']['next']['href']
                # Update the page parameter to the next page number
                params['page'] += 1
                url = next_page_url
            else:
                has_more_pages = False
                break
        else:
            print(f'Failed to get raw contacts information: {response.content}')
            raise Exception('Failed to get raw contacts information')

    # Save raw contacts data to a JSON file
    with open('raw_contacts_data.json', 'w') as json_file:
        json.dump(raw_contacts_data, json_file, indent=4)

# Get catalog elements information
def catalog_elements(kommo_access_token):  
    print('Getting catalog elements information...')
    url = f'{BASE_URL}/api/v4/catalogs/9926/elements'
    headers = {
        'Authorization': f'Bearer {kommo_access_token}',
        'Content-Type': 'application/hal+json',
    }
    params = {
        'with': '',
        'limit': 250,
        'page': 1,
    }
    catalog_elements_data = []
    has_more_pages = True
    # Set up session with retry mechanism
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=0.1, status_forcelist=[500, 502, 503, 504])
    session.mount('https://', HTTPAdapter(max_retries=retries))
    while has_more_pages:
        response = session.get(url, headers=headers, params=params, timeout=30)
        if response.status_code == 200:
            current_page_elements = response.json().get('_embedded', {}).get('elements', [])
            catalog_elements_data.extend(current_page_elements)
            if '_links' in response.json() and 'next' in response.json()['_links']:
                next_page_url = response.json()['_links']['next']['href']
                url = next_page_url
                params = None
            else:
                has_more_pages = False
        else:
            print(f'Failed to get catalog elements information: {response.content}')
            raise Exception('Failed to get catalog elements information')
    print("Catalog elements information retrieved successfully.")
    # Format the data
    formatted_elements = []
    for element in catalog_elements_data:
        formatted_element = {}
        formatted_element['id'] = element.get('id', '')
        formatted_element['name'] = element.get('name', '')
        for custom_field in element.get('custom_fields_values', []):
            field_name = custom_field.get('field_name', '')
            field_value = custom_field.get('values', [{}])[0].get('value', '')
            formatted_element[field_name] = field_value
        formatted_elements.append(formatted_element)
    return formatted_elements

# Define the API request structure
API_REQUEST = {
    'method': 'GET',  # Change to the desired HTTP method (GET, POST, PUT, etc.)
    'endpoint': '/api/v4/leads/<lead_id>',  # Change to the desired API endpoint
    'headers': {
        'Content-Type': 'application/hal+json',
    },
    'params': {
        'with': 'custom_fields_values, contacts',  
    }
}

# Function to make a custom API request and save the response to a JSON file
def custom_request(kommo_access_token, output_file):
    print('Making custom API request...')
    url = f'{BASE_URL}{API_REQUEST["endpoint"]}'
    headers = {
        'Authorization': f'Bearer {kommo_access_token}',
        **API_REQUEST['headers'],
    }
    params = API_REQUEST['params']
    # Set up session with retry mechanism
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=0.1, status_forcelist=[500, 502, 503, 504])
    session.mount('https://', HTTPAdapter(max_retries=retries))
    response = session.request(API_REQUEST['method'], url, headers=headers, params=params, timeout=30)
    if response.status_code == 200:
        response_data = response.json()
        # Process the response data as needed
        with open(output_file, 'w') as file:
            json.dump(response_data, file, indent=4)  # Write response data to the specified JSON file
        print("Custom API request successful.")
        print(f'Response data saved to {output_file}')
    else:
        print(f'Failed to make custom API request: {response.content}')
        raise Exception('Failed to make custom API request')
    #make the function return the response data
    return response_data

# Not currently used, can run this script individually to avoid using main.database
def main():
    #define lastruntdatetimestamp as the first of decemeber 2023
    lastrundatetimestamp = datetime(2023, 9, 9, 0, 0, 0)
    kommo_refresh_token = os.getenv('KOMMO_REFRESH_TOKEN')
    if not kommo_refresh_token:
        raise Exception('No refresh token found.')
    kommo_access_token, kommo_new_refresh_token = generate_access_token()
    kommo_refresh_token = kommo_new_refresh_token
    save_refresh_token(kommo_refresh_token)
    lead_info_list, Kommo_order_items = get_lead_and_catalog_element_information(kommo_access_token, lastrundatetimestamp)
    print_to_json(lead_info_list, 'lead_info.json')
    print_to_json(Kommo_order_items, 'catalog_elements_data.json')



# Execute the main function when the script is run
if __name__ == "__main__":
    main()
