import time
import os
import logging
from Kommo import get_lead_and_catalog_element_information, generate_access_token, save_refresh_token, get_contacts_information, get_all_contacts_information, catalog_elements
from database import insert_data_into_lead_information, create_connection, format_data, insert_data_into_tables, insert_data_into_orderitems_table, update_normalizado_dias, insert_data_into_contact_information, insert_data_into_meli_billing, poblar_nota_de_pedido, Insert_Meli_Visitas, update_meli_visitas, insert_data_into_catalog_elements, insert_data_into_lead_items, insert_data_into_meli_shipping_data
from MeLi_orders import fetch_orders, get_billing_data, read_and_refresh_meli_access_token, fetch_item_visits, get_all_shipping_data
import re
from datetime import datetime
from dotenv import load_dotenv

# Get the absolute path of the script's directory
script_dir = os.path.dirname(os.path.abspath(__file__))

# Define the log file path relative to the script's directory
log_file_path = os.path.join(script_dir, 'pipeline_log.txt')

# Configure logging to log both errors and informational messages
logging.basicConfig(
    filename=log_file_path,
    level=logging.INFO,  # Change to logging.DEBUG to log more details
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt=
    '%Y-%m-%d %H:%M:%S'
)
start_time = time.time()
log_file='pipeline_log.txt'

def extract_lastrundatetimestamp_from_log(log_file):
    try:
        # Read the log file and reverse its lines to search from the end
        with open(log_file, 'r') as file:
            lines = file.readlines()[::-1]

        # Regular expression pattern to match the desired log lines
        pattern_start = r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} - INFO - Script execution starting\.'
        pattern_success = r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} - INFO - Script execution completed successfully\.'

        last_start_timestamp = None  # Initialize to None
        success_found = False

        for line in lines:
            if success_found:
                if re.match(pattern_start, line):
                    # Extract the timestamp portion and convert it to datetime
                    timestamp_str = line.split(' - ')[0]
                    last_start_timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                    break  # Stop searching after finding the last successful execution start
            elif re.match(pattern_success, line):
                success_found = True

        if last_start_timestamp is not None:
            return last_start_timestamp

    except Exception as e:
        print(f"An error occurred while extracting lastrundatetimestamp: {str(e)}")

    return None

try:
    lastrundatetimestamp = extract_lastrundatetimestamp_from_log(log_file)
    logging.info("Script execution starting.")

    # Extract data from Kommo
    print("Extracting data from Kommo...")
    kommo_start_time = time.time()
    kommo_refresh_token = os.getenv('KOMMO_REFRESH_TOKEN')
    if not kommo_refresh_token:
        raise Exception('No refresh token found.')
    kommo_access_token, kommo_new_refresh_token = generate_access_token()
    kommo_refresh_token = kommo_new_refresh_token
    save_refresh_token(kommo_refresh_token)
    lead_information, Kommo_order_items = get_lead_and_catalog_element_information(kommo_access_token, lastrundatetimestamp)
    kommo_end_time = time.time()
    kommo_execution_time = kommo_end_time - kommo_start_time
    print("Data from Kommo extracted successfully. Time taken:", kommo_execution_time, "seconds")

    # Extract contact information from Kommo
    print("Extracting contact information from Kommo...")
    contact_information_start_time = time.time()
    contact_information = get_all_contacts_information(kommo_access_token, lastrundatetimestamp)
    contact_information_end_time = time.time()
    contact_information_execution_time = contact_information_end_time - contact_information_start_time
    print("Contact information from Kommo extracted successfully. Time taken:", contact_information_execution_time, "seconds")
        
    #extract catalog data from kommo
    print("Extracting catalog data from Kommo...")
    catalog_start_time = time.time()
    catalog_elements = catalog_elements(kommo_access_token)
    catalog_end_time = time.time()
    catalog_execution_time = catalog_end_time - catalog_start_time
    print("Catalog data from Kommo extracted successfully. Time taken:", catalog_execution_time, "seconds")

    # Extract data from MeLi
    print("Extracting data from MeLi...")
    meli_access_token = read_and_refresh_meli_access_token() 
    meli_start_time = time.time()
    meli_order_data = fetch_orders(meli_access_token)
    meli_end_time = time.time()
    meli_execution_time = meli_end_time - meli_start_time
    print("Data from MeLi extracted successfully. Time taken:", meli_execution_time, "seconds")

    #extract shipping data from meli
    print("Extracting shipping data from MeLi...")
    meli_shipping_start_time = time.time()
    meli_shipping_data = get_all_shipping_data(meli_order_data, meli_access_token)
    meli_shipping_end_time = time.time()
    meli_shipping_execution_time = meli_shipping_end_time - meli_shipping_start_time
    print("Shipping data from MeLi extracted successfully. Time taken:", meli_shipping_execution_time, "seconds")
    
    # Extract data from MeLi Visitas
    print("Extracting visitas data from MeLi...")
    meli_start_time = time.time()
    meli_visitas = fetch_item_visits(meli_access_token)
    meli_end_time = time.time()
    meli_execution_time = meli_end_time - meli_start_time
    print("Visitas data from MeLi extracted successfully. Time taken:", meli_execution_time, "seconds")
    
    # Extract billing data from MeLi
    print("Extracting billing data from MeLi...")
    billing_start_time = time.time()
    billing_data_dict = {} # List to store billing data for all orders
    billing_data_dict = get_billing_data(meli_order_data, meli_access_token, lastrundatetimestamp)
    billing_end_time = time.time()
    billing_execution_time = billing_end_time - billing_start_time
    print("Billing data extracted successfully. Time taken:", billing_execution_time, "seconds")

    # Create a database connection
    connection = create_connection()

    #insert contact information into database
    print("Inserting contact information...")
    insert_start_time = time.time()
    insert_data_into_contact_information(connection, contact_information)
    insert_end_time = time.time()
    insert_execution_time = insert_end_time - insert_start_time
    print("Contact information inserted successfully. Time taken:", insert_execution_time, "seconds")

    # Insert data into LeadInformation
    print("Inserting data into LeadInformation...")
    insert_start_time = time.time()
    insert_data_into_lead_information(connection, lead_information)
    insert_end_time = time.time()
    insert_execution_time = insert_end_time - insert_start_time
    print("Data inserted into LeadInformation. Time taken:", insert_execution_time, "seconds")

    #insert catalog data into database
    print("Inserting catalog data...")
    insert_catalog_start_time = time.time()
    insert_data_into_catalog_elements(connection, catalog_elements)
    insert_catalog_end_time = time.time()
    insert_catalog_execution_time = insert_catalog_end_time - insert_catalog_start_time
    print("Catalog data inserted successfully. Time taken:", insert_catalog_execution_time, "seconds")

    # Insert data into LeadItems
    print("Inserting data into LeadItems...")
    insert_start_time = time.time()
    insert_data_into_lead_items(connection, Kommo_order_items)
    insert_end_time = time.time()
    insert_execution_time = insert_end_time - insert_start_time
    print("Data inserted into LeadItems. Time taken:", insert_execution_time, "seconds")

    #insert into meli shipping data
    print("Inserting data into MeliShippingData...")
    insert_shipping_start_time = time.time()
    insert_data_into_meli_shipping_data(connection, meli_shipping_data)
    insert_shipping_end_time = time.time()
    insert_shipping_execution_time = insert_shipping_end_time - insert_shipping_start_time
    print("Data inserted into MeliShippingData. Time taken:", insert_shipping_execution_time, "seconds")
    
    
    # Insert data into Orders
    print("Inserting data into Orders...")
    insert_start_time = time.time()
    insert_data_into_tables(connection, meli_order_data)
    insert_end_time = time.time()
    insert_execution_time = insert_end_time - insert_start_time
    print("Data inserted into Orders. Time taken:", insert_execution_time, "seconds")

    # Insert data into Orderitems
    print("Inserting data into Orderitems...")
    insert_items_start_time = time.time()
    insert_data_into_orderitems_table(connection, meli_order_data)
    insert_items_end_time = time.time()
    insert_items_execution_time = insert_items_end_time - insert_items_start_time
    print("Data inserted into Orderitems. Time taken:", insert_items_execution_time, "seconds")
    
    # Insert data into MeliBilling table
    print("Inserting data into MeliBilling...")
    insert_billing_start_time = time.time()
    insert_data_into_meli_billing(connection, billing_data_dict)
    insert_billing_end_time = time.time()
    insert_billing_execution_time = insert_billing_end_time - insert_billing_start_time
    print("Data inserted into MeliBilling. Time taken:", insert_billing_execution_time, "seconds")
    
    # Insert data into Meli_Visitas table
    print("Inserting data into MeliVisitas...")
    insert_visitas_start_time = time.time()
    Insert_Meli_Visitas(connection, meli_visitas)
    insert_visitas_end_time = time.time()
    insert_visitas_execution_time = insert_visitas_end_time - insert_visitas_start_time
    print("Data inserted into Meli_Visitas. Time taken:", insert_visitas_execution_time, "seconds")

    # Update meli visitas
    print("Updating meli visitas...")
    update_start_time = time.time()
    update_meli_visitas()
    update_end_time = time.time()
    update_execution_time = update_end_time - update_start_time
    print("meli visitas updated successfully. Time taken:", update_execution_time, "seconds")

    # Update normalizado_dias
    print("Updating normalizado_dias...")
    update_start_time = time.time()
    update_normalizado_dias()
    update_end_time = time.time()
    update_execution_time = update_end_time - update_start_time
    print("normalizado_dias updated successfully. Time taken:", update_execution_time, "seconds")

    # Insert data into NotaDePedido
    print("Inserting data into NotaDePedido...")
    insert_nota_de_pedido_start_time = time.time()
    poblar_nota_de_pedido(connection)
    insert_nota_de_pedido_end_time = time.time()
    insert_nota_de_pedido_execution_time = insert_nota_de_pedido_end_time - insert_nota_de_pedido_start_time
    print("Data inserted into NotaDePedido. Time taken:", insert_nota_de_pedido_execution_time, "seconds")

    end_time = time.time()
    total_execution_time = end_time - start_time
    print("Total execution time:", total_execution_time, "seconds")
    logging.info("Script execution completed successfully.")
except Exception as e:
    print('An error occurred:', e)
    logging.info(f"An error occurred: {e}")
