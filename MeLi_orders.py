import requests
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv, set_key
import os
from dateutil.relativedelta import relativedelta
from datetime import timezone

load_dotenv()

#Reads the access token from the .env file and refreshes it
def read_and_refresh_meli_access_token():
    meli_app_id = os.getenv('MELI_APP_ID')
    meli_secret_key = os.getenv('MELI_CLIENT_SECRET')
    meli_refresh_token = os.getenv('MELI_REFRESH_TOKEN')
    url = 'https://api.mercadolibre.com/oauth/token'
    headers = {
        'accept': 'application/json',
        'content-type': 'application/x-www-form-urlencoded'
    }
    data = {
        'grant_type': 'refresh_token',
        'client_id': meli_app_id,
        'client_secret': meli_secret_key,
        'refresh_token': meli_refresh_token,
    }
    try:
        response = requests.post(url, headers=headers, data=data)
        response.raise_for_status()
        access_token_data = response.json()
        if access_token_data:
            new_access_token = access_token_data['access_token']
            new_refresh_token = access_token_data['refresh_token']
            # Update the .env file with the new access token and refresh token
            set_key('.env', 'ACCESS_TOKEN', new_access_token)
            set_key('.env', 'MELI_REFRESH_TOKEN', new_refresh_token)
            print("Access token refreshed successfully.")
            return new_access_token  # Return the new access token
    except requests.exceptions.RequestException as e:
        print(f"Error: {e}")
        return None

# Fetches all orders from the last 30 days
def fetch_orders(access_token):
    # Perform the request with the seller ID from .env and the default limit (50)
    seller_id = os.getenv('MELI_SELLER_ID')
    url = f'https://api.mercadolibre.com/orders/search?seller={seller_id}'
    # Calculate the start date as today minus 30 days
    today = datetime.utcnow()
    start_date = today - timedelta(days=10)
    start_date_str = start_date.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    end_date_str = today.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    orders = []
    params = {
        'order.date_last_updated.from': start_date_str,
        'order.date_last_updated.to': end_date_str,
        'sort': 'date_desc',
    }
    offset = 0
    limit = 50
    while True:
        params['offset'] = offset
        params['limit'] = limit
        response = requests.get(url, headers={'Authorization': f'Bearer {access_token}'}, params=params)
        response.raise_for_status()
        data = response.json()
        orders.extend(data['results'])
        total_orders = data['paging']['total']
        offset += limit
        if offset >= total_orders:
            break
    return orders

# Fetches billing data for orders, one individual request per order ID, has a limit of fetching orders using the last run timestamp form pipeline_log.txt 
def get_billing_data(orders, access_token, last_run_timestamp):
    billing_data_dict = {}  # Dictionary to store billing data for all orders
    for order in orders:
        order_id = order.get('id')  # Extract the order ID correctly
        date_last_updated_str = order.get('date_last_updated')        
        # Convert date_last_updated to GMT-3 timezone
        date_last_updated = datetime.strptime(date_last_updated_str, "%Y-%m-%dT%H:%M:%S%z")
        gmt_minus_3 = date_last_updated.astimezone(timezone(timedelta(hours=-3)))        
        # Convert GMT-3 datetime back to offset-naive datetime
        date_last_updated_naive = gmt_minus_3.replace(tzinfo=None)        
        # Check if the order is updated after the last run timestamp
        if date_last_updated_naive >= last_run_timestamp:
            if order_id:
                url = f'https://api.mercadolibre.com/orders/{order_id}/billing_info'
                try:
                    response = requests.get(url, headers={'Authorization': f'Bearer {access_token}'})
                    response.raise_for_status()
                    billing_info = response.json()
                    billing_info['order_id'] = order_id
                    additional_info = billing_info['billing_info']['additional_info']
                    billing_data_dict[order_id] = additional_info
                    # Print a message indicating that the order passed the check
                    #print(f"Order {order_id} passed the check. Date Last Updated: {date_last_updated_naive}, Last Run Timestamp: {last_run_timestamp}")
                except requests.exceptions.RequestException as e:
                    print(f"Error fetching billing data for order {order_id}: {e}")
    return billing_data_dict

# Fetches shipping data for orders, one individual request per order ID, has a limit of fetching orders using the last run timestamp form pipeline_log.txt 
def get_shipping_data(orders, access_token, last_run_timestamp):
    shipping_data_dict = {}  # Dictionary to store billing data for all orders
    for order in orders:
        order_id = order.get('id')  # Extract the order ID correctly
        date_last_updated_str = order.get('date_last_updated')        
        # Convert date_last_updated to GMT-3 timezone
        date_last_updated = datetime.strptime(date_last_updated_str, "%Y-%m-%dT%H:%M:%S%z")
        gmt_minus_3 = date_last_updated.astimezone(timezone(timedelta(hours=-3)))        
        # Convert GMT-3 datetime back to offset-naive datetime
        date_last_updated_naive = gmt_minus_3.replace(tzinfo=None)        
        # Check if the order is updated after the last run timestamp
        if date_last_updated_naive >= last_run_timestamp:
            if order_id:
                url = f'https://api.mercadolibre.com/orders/{order_id}/shipments'
                try:
                    response = requests.get(url, headers={'Authorization': f'Bearer {access_token}'})
                    response.raise_for_status()
                    shipping_info = response.json()
                    shipping_info['order_id'] = order_id
                    additional_info = shipping_info['shipping_info']['additional_info']
                    shipping_data_dict[order_id] = additional_info
                    # Print a message indicating that the order passed the check
                    #print(f"Order {order_id} passed the check. Date Last Updated: {date_last_updated_naive}, Last Run Timestamp: {last_run_timestamp}")
                except requests.exceptions.RequestException as e:
                    print(f"Error fetching shipping data for order {order_id}: {e}")
    return shipping_data_dict

def get_all_shipping_data(orders, access_token):
    shipping_data_list = []  # List to store shipping data for all orders
    for order in orders:
        shipping_info = order.get('shipping', {})
        shipping_id = shipping_info.get('id')
        order_id = order.get('id')
        if shipping_id:
            url = f'https://api.mercadolibre.com/shipments/{shipping_id}'
            try:
                headers = {
                    'Authorization': f'Bearer {access_token}',
                    'x-format-new': 'true'  # Include the x-format-new parameter
                }
                response = requests.get(url, headers=headers)
                response.raise_for_status()
                shipping_data = response.json()

                # Extract relevant information
                destination_info = shipping_data.get('destination', {})
                lead_time_info = shipping_data.get('lead_time', {})

                entry = {
                    "order_id": order_id,
                    "id": shipping_data.get('id'),
                    "mode": shipping_data.get('logistic', {}).get('mode'),
                    "type": shipping_data.get('logistic', {}).get('type'),
                    "direction": shipping_data.get('logistic', {}).get('direction'),
                    "receiver_name": destination_info.get('receiver_name'),
                    "country_name": destination_info.get('shipping_address', {}).get('country', {}).get('name'),
                    "city_name": destination_info.get('shipping_address', {}).get('city', {}).get('name'),
                    "street_name": destination_info.get('shipping_address', {}).get('street_name'),
                    "zip_code": destination_info.get('shipping_address', {}).get('zip_code'),
                    "street_number": destination_info.get('shipping_address', {}).get('street_number'),
                    "comment": destination_info.get('shipping_address', {}).get('comment'),
                    "state_name": destination_info.get('shipping_address', {}).get('state', {}).get('name'),
                    "cost": lead_time_info.get('cost'),  # Extract cost, may be None if not present
                    "cost_type": lead_time_info.get('cost_type')  # Extract cost_type, may be None if not present
                }

                shipping_data_list.append(entry)

            except requests.exceptions.RequestException as e:
                print(f"Error fetching shipping data for shipment ID {shipping_id}: {e}")
    return shipping_data_list

def get_raw_shipping_data(orders, access_token):
    raw_shipping_data_list = []  # List to store raw shipping data for all orders
    for order in orders:
        shipping_info = order.get('shipping', {})
        shipping_id = shipping_info.get('id')
        if shipping_id:
            url = f'https://api.mercadolibre.com/shipments/{shipping_id}'
            try:
                headers = {
                    'Authorization': f'Bearer {access_token}',
                    'x-format-new': 'true'  # Include the x-format-new parameter
                }
                response = requests.get(url, headers=headers)
                response.raise_for_status()
                raw_shipping_data = response.json()

                raw_shipping_data_list.append(raw_shipping_data)

            except requests.exceptions.RequestException as e:
                print(f"Error fetching shipping data for shipment ID {shipping_id}: {e}")

    return raw_shipping_data_list

#Fetches item visits for the last 10 days
def fetch_item_visits(access_token):
    # Perform the request with the seller ID from .env
    user_id = os.getenv('MELI_SELLER_ID')
    url = f'https://api.mercadolibre.com/users/{user_id}/items_visits'
    # Calculate the start and end dates for the current year
    today = datetime.utcnow()
    start_date = today - relativedelta(days=10)
    formatted_output = []
    while today >= start_date:
        start_date_str = today.strftime("%Y-%m-%dT%H:%M:%S.%f-00:00")
        end_date_str = (today + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.%f-00:00")
        # Convert start_date_str and end_date_str to GMT-3 timezone
        start_date_utc = datetime.strptime(start_date_str, "%Y-%m-%dT%H:%M:%S.%f-00:00")
        start_date_gmt_minus_3 = start_date_utc.astimezone(timezone(timedelta(hours=-3)))
        end_date_utc = datetime.strptime(end_date_str, "%Y-%m-%dT%H:%M:%S.%f-00:00")
        end_date_gmt_minus_3 = end_date_utc.astimezone(timezone(timedelta(hours=-3)))
        start_date_str_gmt_minus_3 = start_date_gmt_minus_3.strftime("%Y-%m-%dT%H:%M:%S.%f")
        end_date_str_gmt_minus_3 = end_date_gmt_minus_3.strftime("%Y-%m-%dT%H:%M:%S.%f")
        params = {
            'date_from': start_date_str_gmt_minus_3,
            'date_to': end_date_str_gmt_minus_3,
        }
        response = requests.get(url, headers={'Authorization': f'Bearer {access_token}'}, params=params)
        response.raise_for_status()
        data = response.json()
        # Format the output
        date = datetime.strptime(data["date_from"], "%Y-%m-%dT%H:%M:%SZ").strftime("%m/%d/%Y")
        visits = data["total_visits"]
        formatted_output.append({"Date": date, "Visits": visits})
        # Subtract a day from today for the next iteration
        today -= timedelta(days=1)
    return formatted_output  # return the formatted output

def fetch_items_by_nickname(access_token, SITE_ID, NICKNAME):
    url = f'https://api.mercadolibre.com/sites/{SITE_ID}/search?nickname={NICKNAME}'
    response = requests.get(url, headers={'Authorization': f'Bearer {access_token}'})
    response.raise_for_status()
    publicaciones = response.json()
    return publicaciones

def main():

    access_token = read_and_refresh_meli_access_token()
    if access_token:
        orders = fetch_orders(access_token)
        #make the script print orders data to json file called orders.json
        with open('meliorders.json', 'w') as file:
            json.dump(orders, file, indent=4)

if __name__ == "__main__":
    main()


