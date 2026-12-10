import pyodbc
import datetime
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Database configuration
DATABASE_NAME = os.getenv('DATABASE_NAME')
TABLE_NAME = os.getenv('TABLE_NAME')
DATABASE_SERVER = os.getenv('DATABASE_SERVER')
# New authentication parameters
USER = os.getenv('DB_USER')
PASSWORD = os.getenv('DB_PASSWORD')

def create_connection():
    """
    Create a connection to the database using the specified parameters.
    This function establishes a connection to the SQL Server database.
    :return: A pyodbc connection object.
    """
    connection_string = f'DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={DATABASE_SERVER};DATABASE={DATABASE_NAME};UID={USER};PWD={PASSWORD};Encrypt=No'
    return pyodbc.connect(connection_string)

#Format data from kommo api 
def format_data(lead_information):
    formatted_lead_information = []
    for lead in lead_information:
        formatted_lead = {
            'id': lead['id'],
            'price': max(lead['price'], 0),
            'responsible_user_id': lead['responsible_user_id'],
            'status_id': lead['status_id'],
            'created_at': None if lead['created_at'] == 0 else lead['created_at'],
            'updated_at': None if lead['updated_at'] == 0 else lead['updated_at'],
            'closed_at': None if lead['closed_at'] == 0 else lead['closed_at'],
            'factura': lead['factura'],  
            'contact_id': lead['contact_id'], 
            'entrega': lead['entrega'], 
            'tags': ', '.join(lead['tags']) if lead['tags'] else None
        }
        formatted_lead_information.append(formatted_lead)
    return formatted_lead_information

# Insert data into lead_information table from kommo api
def insert_data_into_lead_information(connection, formatted_lead_information):
    cursor = connection.cursor()

    merge_query = f'''
    MERGE INTO {TABLE_NAME} AS target
    USING (VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)) AS source (id, price, responsible_user_id, status_id, created_at, updated_at, closed_at, factura, contact_id, entrega, tags, fuente)
    ON target.id = source.id
    WHEN MATCHED THEN
        UPDATE SET
            target.price = source.price,
            target.responsible_user_id = source.responsible_user_id,
            target.status_id = source.status_id,
            target.created_at = CASE WHEN source.created_at = '' THEN NULL ELSE source.created_at END,
            target.updated_at = CASE WHEN source.updated_at = '' THEN NULL ELSE source.updated_at END,
            target.closed_at = CASE WHEN source.closed_at = '' THEN NULL ELSE source.closed_at END,
            target.factura = source.factura,
            target.contact_id = source.contact_id,
            target.entrega = source.entrega,
            target.tags = source.tags,
            target.fuente = source.fuente
    WHEN NOT MATCHED THEN
        INSERT (id, price, responsible_user_id, status_id, created_at, updated_at, closed_at, factura, contact_id, entrega, tags, fuente)
        VALUES (
            source.id, source.price, source.responsible_user_id, source.status_id,
            CASE WHEN source.created_at = '' THEN NULL ELSE source.created_at END,
            CASE WHEN source.updated_at = '' THEN NULL ELSE source.updated_at END,
            CASE WHEN source.closed_at = '' THEN NULL ELSE source.closed_at END,
            source.factura,
            source.contact_id,
            source.entrega,
            source.tags,
            source.fuente
        );
    '''

    # Batch insert parameters
    batch_size = 500  # You can adjust this based on performance testing
    batch_parameters = []

    for lead in formatted_lead_information:
        batch_parameters.append((
            lead['id'],
            lead['price'],
            lead['responsible_user_id'],
            lead['status_id'],
            lead['created_at'],
            lead['updated_at'],
            lead['closed_at'],
            lead['factura'],
            lead['contact_id'],
            lead['entrega'],
            lead['tags'],
            lead['fuente']
        ))
        if len(batch_parameters) >= batch_size:
            # Execute batch insert
            cursor.executemany(merge_query, batch_parameters)
            batch_parameters = []

    if batch_parameters:
        # Insert any remaining leads in the batch
        cursor.executemany(merge_query, batch_parameters)

    connection.commit()  # Commit the changes to the database

#Insert data into kommo_contacts table from kommo api    
def insert_data_into_contact_information(connection, contacts_data):
    cursor = connection.cursor()

    merge_query = f'''
    MERGE INTO kommo_contacts AS target
    USING (VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)) AS source (
        id, name, phone, email, dni_cuit, localidad, codigo_postal, direccion, tipo_documento, situacion_iva, provincia)
    ON target.id = source.id
    WHEN MATCHED THEN
        UPDATE SET
            target.name = source.name,
            target.phone = source.phone,
            target.email = source.email,
            target.dni_cuit = source.dni_cuit,
            target.localidad = source.localidad,
            target.codigo_postal = source.codigo_postal,
            target.direccion = source.direccion,
            target.tipo_documento = source.tipo_documento,
            target.situacion_iva = source.situacion_iva,
            target.provincia = source.provincia
    WHEN NOT MATCHED THEN
        INSERT (id, name, phone, email, dni_cuit, localidad, codigo_postal, direccion, tipo_documento, situacion_iva, provincia)
        VALUES (
            source.id,
            source.name,
            source.phone,
            source.email,
            source.dni_cuit,
            source.localidad,
            source.codigo_postal,
            source.direccion,
            source.tipo_documento,
            source.situacion_iva,
            source.provincia
        );
    '''

    # Batch insert parameters
    batch_size = 500  # You can adjust this based on performance testing
    batch_parameters = []

    for contact in contacts_data:
        batch_parameters.append((
            contact['id'],
            contact['name'],
            contact['phone'],
            contact['email'],
            contact['dni_cuit'],
            contact['localidad'],
            contact['codigo_postal'],
            contact['direccion'],
            contact.get('tipo_documento', None),  # Add tipo_documento
            contact.get('situacion_iva', None),    # Add situacion_iva
            contact.get('provincia', None)         # Add provincia
        ))

        if len(batch_parameters) >= batch_size:
            # Execute batch insert
            cursor.executemany(merge_query, batch_parameters)
            batch_parameters = []

    if batch_parameters:
        # Insert any remaining contacts in the batch
        cursor.executemany(merge_query, batch_parameters)

    connection.commit()  # Commit the changes to the database

# Insert data into kommo_lead_items table
def insert_data_into_lead_items(connection, lead_items_data):
    cursor = connection.cursor()

    merge_query = '''
    MERGE INTO kommo_lead_items AS target
    USING (VALUES (?, ?, ?)) AS source (lead_id, catalog_element_id, quantity)
    ON target.lead_id = source.lead_id AND target.catalog_element_id = source.catalog_element_id
    WHEN MATCHED THEN
        UPDATE SET
            target.quantity = source.quantity
    WHEN NOT MATCHED THEN
        INSERT (lead_id, catalog_element_id, quantity)
        VALUES (source.lead_id, source.catalog_element_id, source.quantity);
    '''

    # Batch insert parameters
    batch_size = 500  # You can adjust this based on performance testing
    batch_parameters = []

    for item in lead_items_data:
        batch_parameters.append((item['lead_id'], item['catalog_element_id'], item['quantity']))

        if len(batch_parameters) >= batch_size:
            try:
                # Execute batch insert
                cursor.executemany(merge_query, batch_parameters)
                connection.commit()
            except pyodbc.Error as e:
                connection.rollback()  # Roll back changes on error
                # Log the error and relevant details
                print(f"Error: {e}")
                # You can add more detailed logging if needed

            batch_parameters = []

    if batch_parameters:
        try:
            # Insert any remaining lead items in the batch
            cursor.executemany(merge_query, batch_parameters)
            connection.commit()
        except pyodbc.Error as e:
            connection.rollback()  # Roll back changes on error
            # Log the error and relevant details
            print(f"Error: {e}")
            # You can add more detailed logging if needed

    connection.commit()  # Commit the final changes to the database

#Convert value to float avoids error when converting none to float
def safe_float(value):

    if value is not None:
        return float(value)
    return None

#Format to date data type and correct the timezone. 
def format_date(date_str):
    if date_str:
        try:
            dt = datetime.datetime.fromisoformat(date_str[:-6])
            dt = dt + datetime.timedelta(hours=1)  # add one hour
            return dt
        except ValueError:
            print("Invalid date format:", date_str)
    return None

#Insert data into orders table from meli api
def insert_data_into_tables(connection, orders_data):
    cursor = connection.cursor()
    try:
        for order in orders_data:
            order_id = order['id']
            buyer_id = order.get('buyer', {}).get('id')
            seller_id = order.get('seller', {}).get('id')
            total_amount = safe_float(order.get('total_amount'))
            paid_amount = safe_float(order.get('paid_amount'))
            currency_id = order.get('currency_id')
            status = order.get('status')
            date_created_str = order.get('date_created', '')
            date_created = format_date(date_created_str)
            expiration_date_str = order.get('expiration_date', '')
            expiration_date = format_date(expiration_date_str)
            date_closed_str = order.get('date_closed', '')
            date_closed = format_date(date_closed_str)
            fulfilled = order.get('fulfilled')
            shipping_id = order.get('shipping', {}).get('id')
            context_channel = order.get('context', {}).get('channel')
            context_site = order.get('context', {}).get('site')
            date_last_updated_str = order.get('date_last_updated', '')
            date_last_updated = format_date(date_last_updated_str)
            
            # Insert or update into Orders table
            cursor.execute("SELECT 1 FROM Orders WHERE order_id = ?", order_id)
            if cursor.fetchone():
                cursor.execute(
                    "UPDATE Orders SET buyer_id = ?, seller_id = ?, total_amount = ?, paid_amount = ?, "
                    "currency_id = ?, status = ?, date_created = ?, expiration_date = ?, date_closed = ?, "
                    "fulfilled = ?, shipping_id = ?, context_channel = ?, context_site = ?, "
                    "date_last_updated = ? "
                    "WHERE order_id = ?",
                    buyer_id, seller_id, total_amount, paid_amount, currency_id, status,
                    date_created, expiration_date, date_closed, fulfilled, shipping_id,
                    context_channel, context_site, date_last_updated, order_id
                )
            else:
                cursor.execute(
                    "INSERT INTO Orders (order_id, buyer_id, seller_id, total_amount, paid_amount, "
                    "currency_id, status, date_created, expiration_date, date_closed, fulfilled, "
                    "shipping_id, context_channel, context_site, date_last_updated) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    order_id, buyer_id, seller_id, total_amount, paid_amount, currency_id, status,
                    date_created, expiration_date, date_closed, fulfilled, shipping_id,
                    context_channel, context_site, date_last_updated
                )
            
    except Exception as data_insertion_exception:
        print("An error occurred during data insertion:", data_insertion_exception)
        connection.rollback()  # Rollback changes if an error occurs
    else:
        connection.commit()  # Commit changes if everything is successful
    finally:
        cursor.close()  # Close the cursor

# Insert data into orderitems table from meli api
def insert_data_into_orderitems_table(connection, orders_data):
    cursor = connection.cursor()
    try:
        for order in orders_data:
            order_id = order['id']  # Assuming this is the unique identifier for orders
            order_items = order.get('order_items', [])
            
            for item in order_items:
                item_id = item['item']['id']
                # Generate a unique orderitem ID by concatenating order_id and item_id
                orderitem_id = f"{order_id}_{item_id}"
                title = item['item']['title']
                category_id = item['item']['category_id']
                variation_id = item['item'].get('variation_id')
                seller_custom_field = item['item'].get('seller_custom_field')
                global_price = safe_float(item['item'].get('global_price'))
                net_weight = safe_float(item['item'].get('net_weight'))
                warranty = item['item'].get('warranty')
                condition = item['item'].get('condition')
                seller_sku = item['item'].get('seller_sku')
                quantity = item['quantity']
                unit_price = safe_float(item['unit_price'])
                full_unit_price = safe_float(item['full_unit_price'])
                currency_id_item = item['currency_id']
                manufacturing_days = item.get('manufacturing_days')
                requested_quantity_measure = item['requested_quantity']['measure']
                requested_quantity_value = item['requested_quantity']['value']
                sale_fee = safe_float(item['sale_fee'])
                listing_type_id = item['listing_type_id']
                base_exchange_rate = safe_float(item.get('base_exchange_rate'))
                base_currency_id = item.get('base_currency_id')
                bundle = item.get('bundle')
                element_id = item['element_id']
                
                cursor.execute(
                    "SELECT 1 FROM orderitems WHERE orderitem_id = ?", orderitem_id
                )
                if cursor.fetchone():
                    cursor.execute(
                        "UPDATE orderitems SET "
                        "title = ?, category_id = ?, variation_id = ?, "
                        "seller_custom_field = ?, global_price = ?, "
                        "net_weight = ?, warranty = ?, condition = ?, "
                        "seller_sku = ?, quantity = ?, unit_price = ?, "
                        "full_unit_price = ?, currency_id = ?, manufacturing_days = ?, "
                        "requested_quantity_measure = ?, requested_quantity_value = ?, "
                        "sale_fee = ?, listing_type_id = ?, base_exchange_rate = ?, "
                        "base_currency_id = ?, bundle = ?, element_id = ? "
                        "WHERE orderitem_id = ?",
                        (title, category_id, variation_id, seller_custom_field,
                        global_price, net_weight, warranty, condition,
                        seller_sku, quantity, unit_price, full_unit_price,
                        currency_id_item, manufacturing_days, requested_quantity_measure,
                        requested_quantity_value, sale_fee, listing_type_id, base_exchange_rate,
                        base_currency_id, bundle, element_id, orderitem_id)
                    )
                else:
                    cursor.execute(
                        "INSERT INTO orderitems (orderitem_id, order_id, item_id, title, "
                        "category_id, variation_id, seller_custom_field, global_price, "
                        "net_weight, warranty, condition, seller_sku, quantity, unit_price, "
                        "full_unit_price, currency_id, manufacturing_days, "
                        "requested_quantity_measure, requested_quantity_value, sale_fee, "
                        "listing_type_id, base_exchange_rate, base_currency_id, bundle, "
                        "element_id) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (orderitem_id, order_id, item_id, title, category_id, variation_id,
                        seller_custom_field, global_price, net_weight, warranty, condition,
                        seller_sku, quantity, unit_price, full_unit_price, currency_id_item,
                        manufacturing_days, requested_quantity_measure, requested_quantity_value,
                        sale_fee, listing_type_id, base_exchange_rate, base_currency_id, bundle, element_id)
                    )
            
    except Exception as data_insertion_exception:
        print("An error occurred during data insertion:", data_insertion_exception)
        print("An error occurred during data insertion for orderitem_id:", orderitem_id)
        connection.rollback()  # Rollback changes if an error occurs
    else:
        connection.commit()  # Commit changes if everything is successful
    finally:
        cursor.close()  # Close the cursor

def update_normalizado_dias():
    # Create a connection to the SQL Server database
    connection = create_connection()
    # Create a cursor for executing SQL commands
    cursor = connection.cursor()

    # Update created_at_counter
    merge_created_command = """
    MERGE INTO normalizado_dias AS nd
    USING (
        SELECT
            CASE
                WHEN DATEPART(WEEKDAY, created_at) IN (1, 7) THEN DATEADD(DAY, CASE WHEN DATEPART(WEEKDAY, created_at) = 1 THEN 1 ELSE 2 END, CAST(created_at AS DATE))
                ELSE CAST(created_at AS DATE)
            END AS fecha,
            COUNT(*) AS created_count
        FROM lead_information
        GROUP BY CASE
            WHEN DATEPART(WEEKDAY, created_at) IN (1, 7) THEN DATEADD(DAY, CASE WHEN DATEPART(WEEKDAY, created_at) = 1 THEN 1 ELSE 2 END, CAST(created_at AS DATE))
            ELSE CAST(created_at AS DATE)
        END
    ) AS li ON nd.fecha = li.fecha
    WHEN MATCHED THEN
        UPDATE SET nd.created_at_counter = COALESCE(li.created_count, 0);
    """

    cursor.execute(merge_created_command)

    # Update closed_at_counter
    merge_closed_command = """
    MERGE INTO normalizado_dias AS nd
    USING (
        SELECT
            CASE
                WHEN DATEPART(WEEKDAY, created_at) IN (1, 7) THEN DATEADD(DAY, CASE WHEN DATEPART(WEEKDAY, created_at) = 1 THEN 1 ELSE 2 END, CAST(created_at AS DATE))
                ELSE CAST(created_at AS DATE)
            END AS fecha,
            SUM(CASE WHEN closed_at IS NOT NULL AND status_id = 'lead ganado' AND (tags NOT LIKE '%MercadoLibre%' OR tags IS NULL) THEN 1 ELSE 0 END) AS closed_count
        FROM lead_information
        GROUP BY CASE
            WHEN DATEPART(WEEKDAY, created_at) IN (1, 7) THEN DATEADD(DAY, CASE WHEN DATEPART(WEEKDAY, created_at) = 1 THEN 1 ELSE 2 END, CAST(created_at AS DATE))
            ELSE CAST(created_at AS DATE)
        END
    ) AS li ON nd.fecha = li.fecha
    WHEN MATCHED THEN
        UPDATE SET nd.closed_at_counter = COALESCE(li.closed_count, 0);
    """

    cursor.execute(merge_closed_command)

    # Commit the changes and close the connection
    connection.commit()
    connection.close()

def Insert_Meli_Visitas(connection, data):
    cursor = connection.cursor()
    try:
        for row in data:
            # Convert the date string to a datetime object
            date_str = row["Date"]
            date = datetime.datetime.strptime(date_str, "%m/%d/%Y").date()

            # Get the number of visits
            visits = row["Visits"]

            # Insert or update into meli_visitas table
            cursor.execute("SELECT 1 FROM meli_visitas WHERE fecha = ?", (date,))
            if cursor.fetchone():
                cursor.execute(
                    "UPDATE meli_visitas SET visitas = ? WHERE fecha = ?",
                    (visits, date)
                )
            else:
                cursor.execute(
                    "INSERT INTO meli_visitas (fecha, visitas) VALUES (?, ?)",
                    (date, visits)
                )

    except Exception as data_insertion_exception:
        print("An error occurred during data insertion:", data_insertion_exception)
        connection.rollback()  # Rollback changes if an error occurs
    else:
        connection.commit()  # Commit changes if everything is successful
    finally:
        cursor.close()  # Close the cursor

## Insert data into meli_billing table from meli api
def insert_data_into_meli_billing(connection, billing_data):
    try:
        cursor = connection.cursor()

        # Iterate through the billing data and insert or update each record in the table
        for order_id, billing_info_list in billing_data.items():
            # Create a dictionary to map "type" to "value" for easy access
            billing_info_dict = {item["type"]: item["value"] for item in billing_info_list}

            # Check if street_number is "sn" and set it to None (NULL) in that case
            street_number = billing_info_dict.get("STREET_NUMBER")
            if street_number == "SN":
                street_number = None

            # Check if the record already exists based on the primary key (order_id)
            cursor.execute('''
                SELECT COUNT(*) FROM MELIBillingInfo WHERE order_id = ?
                ''',
                (order_id,)
            )
            row_count = cursor.fetchone()[0]

            if row_count > 0:
                # If the record exists, update it
                cursor.execute('''
                    UPDATE MELIBillingInfo
                    SET
                        doc_type = ?,
                        doc_number = ?,
                        city_name = ?,
                        state_name = ?,
                        last_name = ?,
                        doc_type_additional = ?,
                        street_name = ?,
                        site_id = ?,
                        invoice_type = ?,
                        doc_number_additional = ?,
                        street_number = ?,
                        zip_code = ?,
                        first_name = ?,
                        country_id = ?,
                        taxpayer_type_id = ?,  -- Added the new column
                        comment = ?  -- Added 'comment' column
                    WHERE order_id = ?
                    ''',
                    (
                        billing_info_dict.get("DOC_TYPE"),
                        billing_info_dict.get("DOC_NUMBER"),
                        billing_info_dict.get("CITY_NAME"),
                        billing_info_dict.get("STATE_NAME"),
                        billing_info_dict.get("BUSINESS_NAME"),
                        billing_info_dict.get("DOC_TYPE"),  # Assuming doc_type_additional should be the same as doc_type
                        billing_info_dict.get("STREET_NAME"),
                        billing_info_dict.get("SITE_ID"),
                        billing_info_dict.get("INVOICE_TYPE"),
                        billing_info_dict.get("DOC_NUMBER"),  # Assuming doc_number_additional should be the same as doc_number
                        street_number,  # Use the modified street_number value
                        billing_info_dict.get("ZIP_CODE"),
                        billing_info_dict.get("FIRST_NAME"),
                        billing_info_dict.get("COUNTRY_ID"),
                        billing_info_dict.get("TAXPAYER_TYPE_ID"),  # Added the new column value
                        billing_info_dict.get("COMMENT"),  # Added 'comment' from JSON
                        order_id
                    ))
            else:
                # If the record does not exist, insert it
                cursor.execute('''
                    INSERT INTO MELIBillingInfo (order_id, doc_type, doc_number, city_name, state_name, last_name, doc_type_additional, 
                    street_name, site_id, invoice_type, doc_number_additional, street_number, zip_code, first_name, country_id, taxpayer_type_id, comment)  -- Added the new column and 'comment'
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    order_id,
                    billing_info_dict.get("DOC_TYPE"),
                    billing_info_dict.get("DOC_NUMBER"),
                    billing_info_dict.get("CITY_NAME"),
                    billing_info_dict.get("STATE_NAME"),
                    billing_info_dict.get("BUSINESS_NAME"),
                    billing_info_dict.get("DOC_TYPE"),  # Assuming doc_type_additional should be the same as doc_type
                    billing_info_dict.get("STREET_NAME"),
                    billing_info_dict.get("SITE_ID"),
                    billing_info_dict.get("INVOICE_TYPE"),
                    billing_info_dict.get("DOC_NUMBER"),  # Assuming doc_number_additional should be the same as doc_number
                    street_number,  # Use the modified street_number value
                    billing_info_dict.get("ZIP_CODE"),
                    billing_info_dict.get("FIRST_NAME"),
                    billing_info_dict.get("COUNTRY_ID"),
                    billing_info_dict.get("TAXPAYER_TYPE_ID"),  # Added the new column value
                    billing_info_dict.get("COMMENT")  # Added 'comment' from JSON
                ))

        # Commit the changes and close the database connection
        connection.commit()
        print("Data inserted or updated successfully in the BillingInfo table.")
    except Exception as e:
        print("An error occurred:", str(e))

def insert_data_into_meli_shipping_data(connection, shipping_data_list):
    try:
        cursor = connection.cursor()

        for shipping_entry in shipping_data_list:
            # Check if the record already exists based on the primary key (shipping_id)
            cursor.execute('''
                SELECT COUNT(*) FROM meli_shipping_data WHERE id = ?
                ''',
                (shipping_entry["id"],)
            )
            row_count = cursor.fetchone()[0]

            if row_count > 0:
                # If the record exists, update it
                cursor.execute('''
                    UPDATE meli_shipping_data
                    SET
                        mode = ?,
                        type = ?,
                        direction = ?,
                        receiver_name = ?,
                        country_name = ?,
                        city_name = ?,
                        street_name = ?,
                        zip_code = ?,
                        street_number = ?,
                        comment = ?,
                        state_name = ?,
                        cost = ?,
                        cost_type = ?
                    WHERE id = ?
                    ''',
                    (
                        shipping_entry["mode"],
                        shipping_entry["type"],
                        shipping_entry["direction"],
                        shipping_entry["receiver_name"],
                        shipping_entry["country_name"],
                        shipping_entry["city_name"],
                        shipping_entry["street_name"],
                        shipping_entry["zip_code"],
                        shipping_entry["street_number"],
                        shipping_entry["comment"],
                        shipping_entry["state_name"],
                        shipping_entry["cost"],
                        shipping_entry["cost_type"],
                        shipping_entry["id"]
                    ))
            else:
                # If the record does not exist, insert it
                cursor.execute('''
                    INSERT INTO meli_shipping_data (
                        id, mode, type, direction, order_id, receiver_name, country_name,
                        city_name, street_name, zip_code, street_number, comment,
                        state_name, cost, cost_type
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    shipping_entry["id"],
                    shipping_entry["mode"],
                    shipping_entry["type"],
                    shipping_entry["direction"],
                    shipping_entry["order_id"],
                    shipping_entry["receiver_name"],
                    shipping_entry["country_name"],
                    shipping_entry["city_name"],
                    shipping_entry["street_name"],
                    shipping_entry["zip_code"],
                    shipping_entry["street_number"],
                    shipping_entry["comment"],
                    shipping_entry["state_name"],
                    shipping_entry["cost"],
                    shipping_entry["cost_type"]
                ))

        # Commit the changes and close the database connection
        connection.commit()
        print("Data inserted or updated successfully in the meli_shipping_data table.")
    except Exception as e:
        print("An error occurred:", str(e))

#SQL query to generate notas de pedido table
def poblar_nota_de_pedido(connection):
    cursor = connection.cursor()
    
    merge_query = '''
    MERGE INTO notas_de_pedido AS target
    USING (
        -- Data from kommo
        SELECT
            'kommo' + CAST(li.id AS nvarchar(255)) AS Id,
            CASE 
                WHEN DATEPART(WEEKDAY, li.closed_at) = 1 -- Sunday (1)
                THEN DATEADD(DAY, 1, CAST(CONVERT(VARCHAR(10), li.closed_at, 120) + ' 00:01:00' AS DATETIME))
                WHEN DATEPART(WEEKDAY, li.closed_at) = 7 -- Saturday (7)
                THEN DATEADD(DAY, 2, CAST(CONVERT(VARCHAR(10), li.closed_at, 120) + ' 00:01:00' AS DATETIME))
                WHEN DATEPART(HOUR, li.closed_at) > 17 OR (DATEPART(HOUR, li.closed_at) = 17 AND DATEPART(MINUTE, li.closed_at) >= 55)
                THEN DATEADD(DAY, 1, CAST(CONVERT(VARCHAR(10), li.closed_at, 120) + ' 00:01:00' AS DATETIME))
                ELSE li.closed_at
            END AS fecha_laboral,
            li.closed_at AS fecha,
            li.price AS precio,
            kc.name AS nombre,
            li.product_id AS producto,
            li.quantity AS cantidad,
            li.factura AS factura,
            NULL AS entrega,
            kc.dni_cuit AS dni_cuit,
            kc.direccion AS Direccion,
            kc.codigo_postal AS Cp,
            kc.localidad AS localidad,
            li.id AS internal_id,
            'kommo' AS source
        FROM lead_information AS li
        JOIN kommo_contacts AS kc ON li.contact_id = kc.id
        WHERE li.status_id = 'Lead ganado'
            AND NOT EXISTS (SELECT 1 FROM STRING_SPLIT(li.tags, ',') WHERE RTRIM(LTRIM(value)) = 'MercadoLibre')

        UNION ALL
        -- Data from Meli
        SELECT
            'Meli' + CAST(o.order_id AS nvarchar(255)) AS Id,
            CASE 
                WHEN DATEPART(WEEKDAY, o.date_closed) = 1 -- Sunday (1)
                THEN DATEADD(DAY, 1, CAST(CONVERT(VARCHAR(10), o.date_closed, 120) + ' 00:01:00' AS DATETIME))
                WHEN DATEPART(WEEKDAY, o.date_closed) = 7 -- Saturday (7)
                THEN DATEADD(DAY, 2, CAST(CONVERT(VARCHAR(10), o.date_closed, 120) + ' 00:01:00' AS DATETIME))
                WHEN DATEPART(HOUR, o.date_closed) > 17 OR (DATEPART(HOUR, o.date_closed) = 17 AND DATEPART(MINUTE, o.date_closed) >= 55)
                THEN DATEADD(DAY, 1, CAST(CONVERT(VARCHAR(10), o.date_closed, 120) + ' 00:01:00' AS DATETIME))
                ELSE o.date_closed
            END AS fecha_laboral,
            o.date_closed AS fecha,
            o.total_amount/1.21 AS precio,
            COALESCE(mbi.first_name, '')  + COALESCE(mbi.last_name, '') AS nombre,
            oi.title AS producto,
            oi.quantity AS cantidad,
            mbi.invoice_type AS factura,
            NULL AS entrega,
            mbi.doc_number AS dni_cuit,
            mbi.city_name + ', ' + mbi.street_name + ', ' + CAST(mbi.street_number AS NVARCHAR(255)) AS Direccion,
            mbi.zip_code AS Cp,
            mbi.state_name AS localidad,
            o.order_id AS internal_id,
            'Meli' AS source
        FROM Orders AS o
        JOIN orderitems AS oi ON o.order_id = oi.order_id
        JOIN MELIBillingInfo AS mbi ON o.order_id = mbi.order_id
    ) AS source
    ON target.Id = source.Id
    WHEN MATCHED THEN
        UPDATE SET
            target.fecha = source.fecha,
            target.fecha_laboral = source.fecha_laboral,
            target.precio = source.precio,
            target.nombre = source.nombre,
            target.producto = source.producto,
            target.cantidad = source.cantidad,
            target.factura = source.factura,
            target.entrega = source.entrega,
            target.dni_cuit = source.dni_cuit,
            target.Direccion = source.Direccion,
            target.Cp = source.Cp,
            target.localidad = source.localidad,
            target.internal_id = source.internal_id,
            target.source = source.source
    WHEN NOT MATCHED THEN
        INSERT (
            Id,
            fecha,
            fecha_laboral,
            precio,
            nombre,
            producto,
            cantidad,
            factura,
            entrega,
            dni_cuit,
            Direccion,
            Cp,
            localidad,
            internal_id,
            source
        )
        VALUES (
            source.Id,
            source.fecha,
            source.fecha_laboral,
            source.precio,
            source.nombre,
            source.producto,
            source.cantidad,
            source.factura,
            source.entrega,
            source.dni_cuit,
            source.Direccion,
            source.Cp,
            source.localidad,
            source.internal_id,
            source.source
        );

    '''
    
    cursor.execute(merge_query)
    connection.commit()
    connection.close()

def update_meli_visitas():
    connection = create_connection()
    cursor = connection.cursor()

    # Update the ventas column in meli_visitas
    update_ventas_command = """
    UPDATE meli_visitas
    SET ventas = (
        SELECT COUNT(*)
        FROM Orders
        WHERE CONVERT(DATE, Orders.date_closed) = meli_visitas.fecha
        AND Orders.status = 'paid'
    );
    """
    cursor.execute(update_ventas_command)

    connection.commit()

def insert_data_into_catalog_elements(connection, catalog_elements_data):
    try:
        cursor = connection.cursor()

        # Iterate through the catalog elements data and insert each record into the table
        for element in catalog_elements_data:
            # Check if the record already exists based on the primary key (id)
            cursor.execute('''
                SELECT COUNT(*) FROM CatalogElements WHERE id = ?
                ''',
                (element['id'],)
            )
            row_count = cursor.fetchone()[0]

            if row_count > 0:
                # If the record exists, update it
                cursor.execute('''
                    UPDATE CatalogElements
                    SET
                        name = ?,
                        SKU = ?,
                        Descripcion = ?,
                        Precio = ?,
                        Categoria = ?,
                        Unit = ?
                    WHERE id = ?
                    ''',
                    (
                        element['name'],
                        element.get('SKU', ''),
                        element.get('Descripcion', ''),
                        element.get('Precio', None),
                        element.get('Categoria', ''),
                        element.get('Unit', ''),
                        element['id']
                    ))
            else:
                # If the record does not exist, insert it
                cursor.execute('''
                    INSERT INTO CatalogElements (id, name, SKU, Descripcion, Precio, Categoria, Unit)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    element['id'],
                    element['name'],
                    element.get('SKU', ''),
                    element.get('Descripcion', ''),
                    element.get('Precio', None),
                    element.get('Categoria', ''),
                    element.get('Unit', '')
                ))

        # Commit the changes and close the database connection
        connection.commit()
        print("Data inserted or updated successfully in the CatalogElements table.")
    except Exception as e:
        print("An error occurred:", str(e))
