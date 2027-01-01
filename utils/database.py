import psycopg2

class DatabaseUtil:
    
    def __init__(self, db_config):
        self.db_config = db_config
        try:
            self.connection = psycopg2.connect(**db_config)
        except psycopg2.Error as e:
            print(f"Error connecting to PostgreSQL: {e}")
            self.connection = None
            
    def schema_info(self, schema_name):
        
        try:
        
            schema_info_context = ""
            
            connection = self.connection
            if connection is None:
                print("No database connection available.")
                return None
            cursor = connection.cursor()
            
            schema_info_context = f"Database schema: {schema_name}\n"
            
            cursor.execute("select table_name from information_schema.tables where table_schema  = %s", (schema_name,))
            table_list = cursor.fetchall()
            
            for table in table_list:
                table_name = table[0]
                schema_info_context += f"\nTable: {table_name}\n"
                cursor.execute(f"SELECT column_name, data_type FROM information_schema.columns WHERE table_name = '{table_name}'")
                columns = cursor.fetchall()
                for column in columns:
                    schema_info_context += f"  Column: {column[0]}, Type: {column[1]}\n"
                    
                cursor.execute(f"SELECT * FROM {schema_name}.{table_name} Limit 5")
                sample_data = cursor.fetchall()
                schema_info_context += f"  Sample Data: \n"
                
                for row in sample_data:
                    schema_info_context += f"    {row}\n"
        
        except psycopg2.Error as e:
            print(f"Error retrieving schema information: {e}")
            return None
        
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()
                
        return schema_info_context
    
    def execute_query(self, query):
        try:
            connection = self.connection
            if connection is None:
                print("No database connection available.")
                return None
            cursor = connection.cursor()
            cursor.execute(query)
            result = cursor.fetchall()
            return str(result)
        except psycopg2.Error as e:
            print(f"Error executing query: {e}")
            return None
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()
    
    
# obj = DatabaseUtil({
#     "host": "localhost",
#     "port": 5432,
#     "database": "postgres",
#     "user": "postgres",
#     "password": "password"
# })

# result = obj.schema_info("public")

# with open("schema_info.txt", "w") as f:
#     f.write(result)