import os
import requests
from datetime import datetime
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.protobuf.timestamp_pb2 import Timestamp

# Google Sheets ID and service account key file, read from .env
SPREADSHEET_ID = os.getenv('SPREADSHEET_ID')
SERVICE_ACCOUNT_FILE = os.getenv('GOOGLE_SERVICE_ACCOUNT_FILE')

def update_last_run_timestamp(last_run_timestamp):
    credentials = Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE)
    service = build('sheets', 'v4', credentials=credentials)

    data = [[f"ULTIMA ACTUALIZACION: {last_run_timestamp}"]]

    # Batch update the spreadsheet
    batch_update_values_request_body = {
        'value_input_option': 'USER_ENTERED',
        'data': [
            {
                'range': '1!J1:J1',
                'values': data
            }
        ]
    }
    request = service.spreadsheets().values().batchUpdate(
        spreadsheetId=SPREADSHEET_ID, body=batch_update_values_request_body)
    response = request.execute()

    print('Last run timestamp has been updated in Google Sheets.')

def write_lead_information_to_sheets(lead_information):
    # Initialize Google Sheets API credentials
    credentials = Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE)
    service = build('sheets', 'v4', credentials=credentials)

    # Get the list of parameters (column headers) from the lead_information
    parameters = list(lead_information[0].keys())

    # Prepare the data to be written in the spreadsheet
    data = [parameters]

    for lead in lead_information:
        lead_data = []
        for param in parameters:
            value = lead.get(param)
            # Process data based on the column header (param)
            if value is None:
                value = ''
            elif isinstance(value, list) and len(value) == 0:
                value = ''  # Replace empty lists with a placeholder value
            elif param == 'tags':
                value = ', '.join(value)  # Convert the list of tags to a comma-separated string
            elif isinstance(value, str):
                value = value.encode('utf-8').decode('utf-8')  # Encode and decode the string value using UTF-8
            elif isinstance(value, bytes):
                value = value.decode('utf-8')  # Decode the byte-encoded value using UTF-8
            elif param == 'price':
                # Convert the price to a string for compatibility
                value = str(value)
            elif param in ['created_at', 'updated_at', 'closed_at']:
                # Format the date-time columns as dd/mm/yyyy hh:mm:ss
                timestamp = Timestamp()
                timestamp.FromDatetime(datetime.strptime(value, '%d/%m/%y %H:%M:%S'))
                value = {
                    "timestampValue": timestamp.ToJsonString(),
                    "userEnteredFormat": {
                        "numberFormat": {
                            "type": "DATE_TIME",
                            "pattern": "dd/mm/yyyy hh:mm:ss"
                        }
                    }
                }
            lead_data.append(value)
        data.append(lead_data)

    try:
        # Batch update the spreadsheet with the lead information
        batch_update_values_request_body = {
            'value_input_option': 'USER_ENTERED',
            'data': [
                {
                    'range': '1!A1:' + chr(ord('A') + len(parameters)) + str(len(data)),
                    'values': data
                }
            ]
        }
        request = service.spreadsheets().values().batchUpdate(
            spreadsheetId=SPREADSHEET_ID, body=batch_update_values_request_body)
        response = request.execute()

        print('Lead information has been written to Google Sheets.')
    except HttpError as e:
        print('An error occurred while writing to Google Sheets:', e)
        print('Response content:', e.content)  # Add this print statement to show response content