import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Database credentials
DB_USER = os.getenv("DB_USER", "system")
DB_PASSWORD = os.getenv("DB_PASSWORD", "oracle")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "1521")
DB_SERVICE_NAME = os.getenv("DB_SERVICE_NAME", "orcl")

# Build DSN (Data Source Name)
# Format: host:port/service_name
DB_DSN = f"{DB_HOST}:{DB_PORT}/{DB_SERVICE_NAME}"

# Try to import python-oracledb or cx_Oracle
# cx_Oracle is the legacy driver, python-oracledb is the successor.
# python-oracledb supports "Thin Mode" which doesn't require Oracle Instant Client installed.
USING_ORACLEDB = False
db_module = None

try:
    import oracledb
    
    # Thin mode does not support Oracle 11g. We must enable Thick Mode.
    # Passing the exact path to the extracted Instant Client to fix the DPI-1047 error.
    try:
        oracledb.init_oracle_client(
            lib_dir=r"C:\Users\ram18\Downloads\instantclient-basic-windows.x64-19.31.0.0.0dbru\instantclient_19_31"
        )
    except Exception as e:
        print(f"Warning: Failed to initialize Oracle client. {e}")
        
    db_module = oracledb
    USING_ORACLEDB = True

    print("Database driver: using python-oracledb (Thick Mode)")
except ImportError:
    try:        
        import cx_Oracle
        db_module = cx_Oracle
        USING_ORACLEDB = False
        print("Database driver: using cx_Oracle (requires Oracle Instant Client)")
    except ImportError:
        print("WARNING: Neither 'oracledb' nor 'cx_Oracle' is installed. Database connections will fail.")

def get_db_connection():
    """
    Establish and return a connection to the Oracle database.
    Caller is responsible for closing the connection.
    """
    if db_module is None:
        raise RuntimeError(
            "No Oracle database driver installed. Please run: pip install oracledb or pip install cx_Oracle"
        )
    
    try:
        if USING_ORACLEDB:
            # Connect using python-oracledb
            return db_module.connect(
                user=DB_USER,
                password=DB_PASSWORD,
                dsn=DB_DSN
            )
        else:
            # Connect using cx_Oracle
            return db_module.connect(
                user=DB_USER,
                password=DB_PASSWORD,
                dsn=DB_DSN
            )
    except Exception as e:
        print(f"Database connection error details: user={DB_USER}, dsn={DB_DSN}")
        print(f"Error: {e}")
        raise e
